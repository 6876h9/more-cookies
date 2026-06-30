# More Cookies - picoCTF Web Exploitation Writeup

## Challenge Information

| Field | Value |
|---|---|
| Name | More Cookies |
| Category | Web Exploitation |
| Difficulty | Medium |
| Points | 90 |
| Author | madStacks |
| Flag | `picoCTF{cO0ki3s_yum_0743a307}` |

## Description

> I forgot Cookies can Be modified Client-side, so now I decided to encrypt them!

Instance: `http://wily-courier.picoctf.net:51450/`

### Hints Provided

1. [Homomorphic Encryption (Wikipedia)](https://en.wikipedia.org/wiki/Homomorphic_encryption)
2. The search endpoint is only helpful for telling you if you are admin or not, you won't be able to guess the flag name.

## Vulnerability Class

This challenge is a continuation of picoCTF's earlier "Cookies" series. Where the first
challenge in the series used a plaintext, client-modifiable cookie, this version encrypts
the cookie value, but does so using **AES in CBC (Cipher Block Chaining) mode without any
integrity check (no HMAC, no AEAD)**.

The capitalization in the challenge description, "Cookies can **B**e," is a known stylistic
hint pointing at **CBC**, and is documented as such across multiple independent writeups of
this exact challenge.

The first hint, homomorphic encryption, is the conceptual angle the challenge author wants
the solver to approach the problem from: you do not need to decrypt the cookie or recover
the AES key to change what it represents. CBC mode has a structural property that makes it
behave in a limited, "homomorphic" way under bit manipulation: decryption of a ciphertext
block is the block cipher output XORed with the **previous ciphertext block** (or the IV,
for the first block).

```
P[n] = D(C[n]) XOR C[n-1]
```

This means that flipping a bit in `C[n-1]` flips the **same bit position** in the recovered
plaintext `P[n]`, without requiring knowledge of the encryption key. The tradeoff is that
flipping bits in `C[n-1]` also scrambles `P[n-1]` into effectively random garbage, since that
block is decrypted directly through the block cipher with no XOR correction applied to it.

Because the server performs no integrity verification on the cookie before decrypting and
parsing it, an attacker can systematically corrupt bytes of the ciphertext, resend the
cookie, and observe whether the resulting plaintext happens to satisfy whatever condition the
server checks to grant admin access, all without ever seeing the AES key or the cleartext
cookie structure directly.

## Recon

The challenge page presents a single line of text and gives no further functionality from
the UI itself:

![Challenge landing page](screenshots/01-challenge-page.png)

The full challenge brief, as shown on the picoCTF platform:

![Challenge description and hints](screenshots/02-challenge-description.png)

Inspecting cookies on the page reveals a single relevant cookie, `auth_name`, whose value is
base64 text that, when decoded, decodes to base64 again, and only after a second decode
produces binary ciphertext. This double base64-encoding is the encoding layer wrapped around
the AES-CBC ciphertext; it has no cryptographic significance on its own and exists purely as
a transport encoding so the binary ciphertext survives as a valid cookie value.

## Exploitation

The solve script, `play.py`, automates a CBC bit-flipping attack against the `auth_name`
cookie. It does not attempt to target one specific known bit position. Instead, it performs
an exhaustive corruption sweep:

1. For each of the first 32 byte positions in the decoded ciphertext (covering the IV and
   the first ciphertext block, where corruption has the most direct chance of affecting an
   early plaintext field such as a username or role flag),
2. For each possible XOR mask value from `0` to `127`,
3. The script XORs that single byte, re-encodes the cookie (double base64, matching the
   server's expected format), sends it as `auth_name` in a GET request to the challenge root,
   and checks whether the literal string `picoCTF{` appears anywhere in the response body.

This is a brute-force superset of a true single-bit flip. A single-bit flip only tests 8
possible XOR masks per byte (`1, 2, 4, 8, 16, 32, 64, 128`). Testing the full range up to 127
also exercises multi-bit corruptions of that byte, which is unnecessary for the documented
single-bit admin flag but does not change the underlying attack class; it is still corrupting
one byte position at a time via XOR against the ciphertext, which is the defining mechanic of
a CBC bit-flipping attack.

Requests are dispatched concurrently using a `ThreadPoolExecutor` with 50 worker threads
against all 4,096 position/mask combinations (`32 x 128`), with progress tracked via `tqdm`.
The first response containing `picoCTF{` short-circuits the executor and the script exits.

### Script Source

See [`play.py`](play.py) for the full exploit. Dependencies are listed in
[`requirements.txt`](requirements.txt).

```
pip install -r requirements.txt
python3 play.py
```

Note: the cookie value and instance URL in this script are hardcoded to the specific picoCTF
instance that was active at solve time. picoCTF assigns a fresh instance URL and a fresh
session cookie on every restart, so both values must be replaced with the current instance's
values before reuse. The cookie can be obtained from browser developer tools after loading
the challenge page once.

## Execution and Result

```
[*] Starting High-Speed CBC Bit-Flipping Attack...
Striking Server:  29%|##########                          | 1188/4096 [00:14<00:37, 77.43it/s]

[+] Success! Flag Found!
Flag: picoCTF{cO0ki3s_yum_0743a307}
```

![Exploit execution and flag capture](screenshots/03-exploit-execution.png)

The flag was recovered after 1,188 of 4,096 total combinations, roughly 29 percent through
the sweep, confirming the vulnerable byte position fell early in the search space rather than
requiring an exhaustive run.

A second invocation of the script is visible continuing past the first solve in the same
terminal session; this was manually interrupted with `Ctrl+C` after the flag had already been
captured, not a script failure. The resulting `KeyboardInterrupt` traceback during Python's
threading shutdown is expected behavior when a `ThreadPoolExecutor` is torn down mid-run and
has no bearing on the validity of the flag obtained in the first run.

## Flag

```
picoCTF{cO0ki3s_yum_0743a307}
```

## Key Takeaways

- Encrypting a cookie does not, by itself, protect its integrity. AES-CBC without an
  authentication mechanism (HMAC, or an AEAD mode such as GCM) is malleable: an attacker who
  cannot decrypt the cookie can still predictably corrupt specific bits of the decrypted
  plaintext by manipulating the preceding ciphertext block.
- Server-side authorization state should never be derived solely from a value the client can
  tamper with, even when that value is encrypted, unless the encryption scheme also
  guarantees integrity.
- The correct mitigation is authenticated encryption (AES-GCM, or AES-CBC plus a verified
  HMAC computed over the ciphertext) so that any bit-level tampering is detected and the
  request rejected before decryption output is ever trusted.

## References

- [Homomorphic Encryption, Wikipedia](https://en.wikipedia.org/wiki/Homomorphic_encryption)
- [CBC Bit-Flipping Attack, Bernardo de Araujo](https://bernardoamc.com/cbc-bitflipping-attack/)
- [Bit Flipping Attack on CBC: Change of the IV, DEV Community](https://dev.to/moritzhoeppner/bitflip-attack-on-cbc-change-of-the-iv-6ml)
