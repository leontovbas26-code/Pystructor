"use strict";

const fs = require("node:fs");
const { constants, privateDecrypt } = require("node:crypto");

const PASSWORD_MARKER_RE = /<!-- pystructor-online-build-password:v1:([A-Za-z0-9_-]+) -->/g;
const ARCHIVE_PASSWORD_RE = /^[A-Za-z0-9]{24}$/;

function decryptArchivePassword(issueBody, privateKeyPem) {
  if (typeof issueBody !== "string") throw new Error("The issue body is missing.");
  const matches = [...issueBody.matchAll(PASSWORD_MARKER_RE)];
  if (matches.length !== 1) throw new Error("The issue must contain exactly one encrypted archive password.");
  if (typeof privateKeyPem !== "string" || !privateKeyPem.trim()) {
    throw new Error("The repository secret PYSTRUCTOR_ONLINE_BUILD_PRIVATE_KEY is not configured.");
  }

  const token = matches[0][1];
  const encryptedPassword = Buffer.from(token, "base64url");
  if (encryptedPassword.toString("base64url") !== token || encryptedPassword.length > 1024) {
    throw new Error("The encrypted archive password has an invalid format.");
  }

  let password;
  try {
    password = privateDecrypt(
      {
        key: privateKeyPem,
        padding: constants.RSA_PKCS1_OAEP_PADDING,
        oaepHash: "sha256",
      },
      encryptedPassword,
    ).toString("utf8");
  } catch {
    throw new Error("The encrypted archive password could not be decrypted.");
  }
  if (!ARCHIVE_PASSWORD_RE.test(password)) {
    throw new Error("The decrypted archive password has an invalid format.");
  }
  return password;
}

function exportPasswordToWorkflow() {
  const eventPath = process.env.GITHUB_EVENT_PATH;
  const environmentFile = process.env.GITHUB_ENV;
  if (!eventPath || !environmentFile) throw new Error("Required GitHub Actions event files are unavailable.");

  const event = JSON.parse(fs.readFileSync(eventPath, "utf8"));
  const password = decryptArchivePassword(
    event?.issue?.body,
    process.env.PYSTRUCTOR_ONLINE_BUILD_PRIVATE_KEY,
  );

  // Register the value with the runner's secret masker before exporting it.
  process.stdout.write(`::add-mask::${password}\n`);
  fs.appendFileSync(environmentFile, `PYSTRUCTOR_ARCHIVE_PASSWORD=${password}\n`, { encoding: "utf8", mode: 0o600 });
}

module.exports = { decryptArchivePassword, exportPasswordToWorkflow };

if (require.main === module) {
  try {
    exportPasswordToWorkflow();
  } catch (error) {
    console.error(error.message || "Could not prepare the encrypted archive password.");
    process.exitCode = 1;
  }
}
