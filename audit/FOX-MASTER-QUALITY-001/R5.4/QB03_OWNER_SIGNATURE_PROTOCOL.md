# QB-03 owner approval signature protocol

Status: implementation in PR #12; verification pending. No owner key is enrolled yet.

## Security model

An approval is valid only when all of the following hold:

1. The release manifest and every exported asset pass the existing file-byte checks.
2. The approval digest matches the exact canonical release manifest.
3. An OpenSSH SSHSIG signature verifies against the pinned `allowed_signers` file.
4. The signature namespace is exactly `fox-media-owner`.
5. The signed payload contains the domain string `FOX-MEDIA-OWNER-APPROVAL-v1`, release id, release digest, owner principal, timestamp and exact target platforms.
6. The matching approval audit record and externally retained record hash validate.

The GitHub repository owner principal is `Vetal9001`; this is the proposed signer identity, not proof that a key has been enrolled.

## Key handling

- Use an Ed25519 SSH key dedicated to FOX MEDIA approvals.
- Keep the private key only on the owner's device. Never commit it, upload it, or send it in chat.
- Add the public key to the GitHub account `Vetal9001` under **Settings → SSH and GPG keys → New SSH signing key**. This links the signing key to the repository-owner account rather than relying only on a self-declared principal.
- Share only the public key line (`ssh-ed25519 AAAA... comment`) and its SHA256 fingerprint. Never share the private key.
- The public key is enrolled as one line in `allowed_signers` with principal `Vetal9001`.
- Before trusting it, issue a fresh random challenge and require a valid SSHSIG signature over that challenge using namespace `fox-media-owner-enrollment`. Verify it against the proposed public key and confirm the same key is registered as a GitHub SSH signing key for `Vetal9001`.
- Only after both account association and possession challenge succeed may the public key be committed to the protected trust configuration.

## Owner action still required

The owner must provide the public key and sign the one-time challenge. No private key or account password is required. Until both steps are complete, QB-03 remains OPEN and release approval must fail closed.

## Trust dependency

The allowlist is security-critical. QB-04 must protect the default branch and the allowlist from unreviewed changes. A signature against an attacker-replaced allowlist is not a meaningful owner identity guarantee.
