"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const { constants, generateKeyPairSync, publicEncrypt } = require("node:crypto");
const { decryptArchivePassword, exportPasswordToWorkflow } = require("../scripts/decrypt-online-build-password.js");

const { publicKey, privateKey } = generateKeyPairSync("rsa", {
  modulusLength: 3072,
  publicKeyEncoding: { type: "spki", format: "pem" },
  privateKeyEncoding: { type: "pkcs8", format: "pem" },
});
const password = "aB3cD5eF7gH8jK2mN4pQ6rSt";
const encrypted = publicEncrypt(
  {
    key: publicKey,
    padding: constants.RSA_PKCS1_OAEP_PADDING,
    oaepHash: "sha256",
  },
  Buffer.from(password, "utf8"),
).toString("base64url");
const issueBody = `<!-- pystructor-online-build-password:v1:${encrypted} -->`;

assert.equal(decryptArchivePassword(issueBody, privateKey), password);
assert.throws(() => decryptArchivePassword("ordinary issue", privateKey), /exactly one encrypted/);
assert.throws(() => decryptArchivePassword(issueBody, ""), /repository secret/);
assert.throws(() => decryptArchivePassword(`${issueBody}\n${issueBody}`, privateKey), /exactly one encrypted/);
assert.throws(() => decryptArchivePassword("<!-- pystructor-online-build-password:v1:invalid -->", privateKey), /invalid format/);

const temporary = fs.mkdtempSync(path.join(os.tmpdir(), "pystructor-online-password-test-"));
const eventPath = path.join(temporary, "event.json");
const environmentPath = path.join(temporary, "github-env");
fs.writeFileSync(eventPath, JSON.stringify({ issue: { body: issueBody } }), "utf8");
const previousEnvironment = Object.fromEntries(
  ["GITHUB_EVENT_PATH", "GITHUB_ENV", "PYSTRUCTOR_ONLINE_BUILD_PRIVATE_KEY"].map((name) => [name, process.env[name]]),
);
let maskCommand = "";
const originalStdoutWrite = process.stdout.write;
try {
  process.env.GITHUB_EVENT_PATH = eventPath;
  process.env.GITHUB_ENV = environmentPath;
  process.env.PYSTRUCTOR_ONLINE_BUILD_PRIVATE_KEY = privateKey;
  process.stdout.write = (chunk) => { maskCommand += String(chunk); return true; };
  exportPasswordToWorkflow();
} finally {
  process.stdout.write = originalStdoutWrite;
  for (const [name, value] of Object.entries(previousEnvironment)) {
    if (value === undefined) delete process.env[name];
    else process.env[name] = value;
  }
}
assert.equal(maskCommand, `::add-mask::${password}\n`, "the runner must register the password masker before using the value");
assert.equal(fs.readFileSync(environmentPath, "utf8"), `PYSTRUCTOR_ARCHIVE_PASSWORD=${password}\n`);
fs.rmSync(temporary, { recursive: true, force: true });
console.log("Online archive password encryption, decryption, masking, and workflow handoff smoke tests passed.");
