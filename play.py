import requests
from base64 import b64decode, b64encode
from tqdm import tqdm
from concurrent.futures import ThreadPoolExecutor, as_completed
import sys


def bit_flip(pos, bit_value, data):
    try:
        # Decode double-base64 down to raw bytes
        raw = bytearray(b64decode(b64decode(data).decode()))

        # XOR the targeted byte position with the bitmask value
        raw[pos] = raw[pos] ^ bit_value
        return b64encode(b64encode(bytes(raw))).decode()
    except Exception:
        return None


# Your active cookie from the session
cookie = "Zzd1R21ibEppMnQyNGpJTGIwTU1DS3c2NUhCRklhTUIwTU5ZY09NWGxwc0VEQjExNlFVWXE1L1FaRUtudUIxTk9oQXdhaVRIdjVMSFZZZUYxRXA1d0czeStPQkI3RkpsWmJGS2N6bTI2bFhhUCs4OHNPeFcrVjY3dTRRSjRIeUI="

# Your active challenge instance URL
URL = "http://wily-courier.picoctf.net:51450/"

# Max worker threads (keeps performance high without crashing the network)
MAX_THREADS = 50


def test_cookie(position_idx, bit_value):
    auth_cookie = bit_flip(position_idx, bit_value, cookie)
    if not auth_cookie:
        return None

    cookies = {'auth_name': auth_cookie}
    try:
        r = requests.get(URL, cookies=cookies, timeout=3)
        if "picoCTF{" in r.text:
            return r.text
    except requests.exceptions.RequestException:
        pass
    return None


def main():
    print("[*] Starting High-Speed CBC Bit-Flipping Attack...")

    # Generate all position/bit combinations upfront (32 positions * 128 bit masks)
    tasks = []
    for position_idx in range(32):
        for bit_value in range(128):  # 128 is usually enough for single-bit flipping
            tasks.append((position_idx, bit_value))

    total_iterations = len(tasks)

    # Use ThreadPoolExecutor to run web requests concurrently
    with ThreadPoolExecutor(max_workers=MAX_THREADS) as executor:
        future_to_task = {
            executor.submit(test_cookie, pos, bit): (pos, bit) for pos, bit in tasks
        }

        with tqdm(total=total_iterations, desc="Striking Server") as pbar:
            for future in as_completed(future_to_task):
                pbar.update(1)
                result = future.result()

                if result:
                    print("\n\n[+] Success! Flag Found!")
                    try:
                        # Fixed the string splitting bug from the previous block
                        flag = result.split("<code>")[1].split("</code>")[0]
                        print(f"Flag: {flag}")
                    except IndexError:
                        print("Flag found but HTML layout differed. Sample response:")
                        print(result[:600])

                    # Hard stop executor and exit program cleanly
                    executor._threads.clear()
                    sys.exit(0)

    print("\n[-] Bruteforce finished. No flag found. Verify your active cookie.")


if __name__ == "__main__":
    main()
