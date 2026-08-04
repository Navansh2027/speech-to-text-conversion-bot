"""
Clipboard copy diagnostic.
Tells us WHY the selected-text copy is failing.

HOW TO USE:
  1. Run this:  python clip_test.py
  2. It will count down 5 seconds.
  3. During the countdown, click into your browser and SELECT some text.
  4. Leave the selection highlighted; do NOT click away.
  5. Watch what it reports.
"""
import time

try:
    import pyperclip
except ImportError:
    pyperclip = None
try:
    import keyboard
except ImportError:
    keyboard = None

print("pyperclip available:", pyperclip is not None)
print("keyboard available :", keyboard is not None)
print()

# Test 1: can we read the clipboard at all?
print("TEST 1: reading current clipboard...")
try:
    cur = pyperclip.paste()
    print(f"  OK. Current clipboard has {len(cur)} chars: {cur[:60]!r}")
except Exception as e:
    print(f"  FAILED to read clipboard: {e}")

# Test 2: manual copy detection
print("\nTEST 2: MANUAL copy test")
print("  In the next 8 seconds: go select text in your browser,")
print("  then press Ctrl+C YOURSELF (with your own fingers).")
try:
    pyperclip.copy("___CLEARED___")
except Exception as e:
    print(f"  couldn't clear clipboard: {e}")
for i in range(8, 0, -1):
    print(f"   {i}... (select text, then press Ctrl+C yourself)", end="\r")
    time.sleep(1)
print()
try:
    got = pyperclip.paste()
    if got and got != "___CLEARED___":
        print(f"  SUCCESS: clipboard now has {len(got)} chars: {got[:80]!r}")
        print("  -> Manual copy WORKS. The problem is the simulated Ctrl+C.")
    else:
        print("  EMPTY: nothing got copied even manually.")
        print("  -> Either no text was selected, or copy is blocked in that app.")
except Exception as e:
    print(f"  FAILED: {e}")

# Test 3: simulated copy via keyboard
if keyboard:
    print("\nTEST 3: SIMULATED copy test (script presses Ctrl+C)")
    print("  In the next 8 seconds: select text in your browser and LEAVE it selected.")
    print("  Do NOT press anything — the script will send Ctrl+C for you.")
    try:
        pyperclip.copy("___CLEARED2___")
    except Exception:
        pass
    for i in range(8, 0, -1):
        print(f"   {i}... (just select text and wait)        ", end="\r")
        time.sleep(1)
    print()
    # release modifiers, then send ctrl+c
    for k in ('ctrl', 'alt', 'shift'):
        try:
            keyboard.release(k)
        except Exception:
            pass
    time.sleep(0.2)
    keyboard.press_and_release('ctrl+c')
    time.sleep(0.4)
    try:
        got = pyperclip.paste()
        if got and got != "___CLEARED2___":
            print(f"  SUCCESS: simulated Ctrl+C copied {len(got)} chars: {got[:80]!r}")
            print("  -> Simulated copy WORKS in this app.")
        else:
            print("  EMPTY: simulated Ctrl+C did not copy anything.")
            print("  -> The app/browser ignores the synthetic keypress, or focus was lost.")
    except Exception as e:
        print(f"  FAILED: {e}")
else:
    print("\nTEST 3 skipped: keyboard library not available.")

print("\nDone. Tell me the result of each test.")
