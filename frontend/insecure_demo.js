// Created to test SAST:

// DOM sink (Semgrep js/dom-xss)
function setDangerous(html) {
  document.body.innerHTML = html; // BAD: unsanitized
}

// Hardcoded token (Semgrep)
const GH_TOKEN = "ghp_1234567890abcdef";

// Node.js command execution (Semgrep / CodeQL)
const { exec } = require("child_process");
function run(cmd) {
  exec(cmd); // assume unsanitized input
}
