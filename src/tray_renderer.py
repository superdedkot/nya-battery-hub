"""Large BatteryHub-style strip on the left side of the Windows taskbar."""
import ctypes as C
from ctypes import wintypes as W
import json
import os
from pathlib import Path
import sys
import time

from tray_model import TrayDevices, details, strip_left


def main():
    import tkinter as tk
    cache, parent_pid = Path(sys.argv[1]), int(sys.argv[2])
    user = C.WinDLL('user32', use_last_error=True)
    kernel = C.WinDLL('kernel32', use_last_error=True)
    find_window = user.FindWindowW
    find_window.argtypes = [W.LPCWSTR, W.LPCWSTR]
    find_window.restype = W.HWND
    get_rect = user.GetWindowRect
    get_rect.argtypes = [W.HWND, C.POINTER(W.RECT)]
    get_rect.restype = W.BOOL
    kernel.OpenProcess.argtypes = [W.DWORD, W.BOOL, W.DWORD]
    kernel.OpenProcess.restype = W.HANDLE
    parent = kernel.OpenProcess(0x100000, False, parent_pid)
    if not parent:
        raise C.WinError(C.get_last_error())
    wait = kernel.WaitForSingleObject
    wait.argtypes = [W.HANDLE, W.DWORD]
    wait.restype = W.DWORD
    close = kernel.CloseHandle
    close.argtypes = [W.HANDLE]
    close.restype = W.BOOL
    root = tk.Tk(); root.withdraw(); root.overrideredirect(True); root.attributes('-topmost', True)
    transparent = '#010203'
    try: root.wm_attributes('-transparentcolor', transparent)
    except tk.TclError: pass
    canvas = tk.Canvas(root, bg=transparent, highlightthickness=0, bd=0)
    canvas.pack(fill='both', expand=True)
    model, devices = TrayDevices(), {}
    position = 1000
    item_width, strip_height = 90, 28
    card = tk.Toplevel(root)
    card.withdraw()
    card.overrideredirect(True)
    card.attributes('-topmost', True)
    card.configure(bg=transparent)
    card.wm_attributes('-transparentcolor', transparent)
    surface = tk.Canvas(card, bg=transparent, highlightthickness=0, bd=0, width=340)
    surface.pack()
    content = tk.Frame(surface, bg='#25252b')
    heading = tk.Label(content, bg='#25252b', fg='#f3f3f7', justify='left',
                       anchor='w', font=('Segoe UI', 12, 'bold'), wraplength=298)
    heading.pack(fill='x', pady=(0, 8))
    label = tk.Label(content, bg='#25252b', fg='#b9b9c6', justify='left', anchor='w',
                     font=('Segoe UI', 10), wraplength=298)
    label.pack(fill='x')
    surface.create_window(20, 18, anchor='nw', window=content, width=300)

    def update_card(device):
        lines = details(device).splitlines()
        heading.configure(text=lines[0])
        label.configure(text='\n'.join(lines[1:]))
        content.update_idletasks()
        height, width, radius = content.winfo_reqheight() + 36, 340, 18
        surface.configure(height=height)
        surface.delete('rim')
        surface.create_polygon(
            radius, 1, width-radius, 1, width-1, 1, width-1, radius,
            width-1, height-radius, width-1, height-1, width-radius, height-1,
            radius, height-1, 1, height-1, 1, height-radius, 1, radius, 1, 1,
            smooth=True, splinesteps=24, fill='#25252b', outline='#454550', tags='rim')
        surface.tag_lower('rim')
    hovered = None
    stopped = cache.parent / f'tray-stop-{os.getpid()}'

    def report(error=''):
        (cache.parent / 'taskbar-status.json').write_text(json.dumps({
            'pid': os.getpid(), 'error': error, 'iconCount': len(devices),
            'devices': [d.get('name') for d in devices.values()], 'mode': 'taskbar-left'
        }, ensure_ascii=False), encoding='utf-8')

    def place():
        taskbar, rect = find_window('Shell_TrayWnd', None), W.RECT()
        if not taskbar or not get_rect(taskbar, C.byref(rect)): return
        width, height = max(1, 16 + len(devices) * item_width), strip_height
        x = strip_left(rect.left, rect.right, width, position)
        y = rect.top + (rect.bottom - rect.top - height) // 2
        # Explicit signed coordinates also work for taskbars on negative-origin monitors.
        root.geometry(f'{width}x{height}{x:+d}{y:+d}')

    def draw():
        canvas.delete('all')
        for index, device in enumerate(devices.values()):
            x, kind, level = 10 + index * item_width, device.get('kind'), device.get('battery')
            glyph = {'mouse': '🖱', 'headset': '🎧', 'keyboard': '⌨', 'gamepad': '🎮'}.get(kind, '🔋')
            value = '?' if type(level) is not int else f'{level}%'
            color = '#d75c67' if type(level) is int and level <= 10 else '#f3f3f7'
            # Negative Tk font sizes are pixels, not DPI-scaled points.
            canvas.create_text(x, strip_height // 2, anchor='w', text=glyph, fill=color,
                               font=('Segoe UI Emoji', -18))
            canvas.create_text(x + 26, strip_height // 2, anchor='w', text=value, fill=color,
                               font=('Segoe UI', -16))
        place()
        if devices:
            root.deiconify()
        else:
            root.withdraw(); card.withdraw()

    def hover():
        nonlocal hovered
        # Poll the rectangular indicator bounds: transparent pixels otherwise pass
        # mouse events through to Explorer, making ordinary Enter/Leave unreliable.
        px, py = root.winfo_pointerxy()
        x, y = root.winfo_rootx(), root.winfo_rooty()
        index = (px - x - 10) // item_width
        rows = list(devices.values())
        over_strip = (root.state() != 'withdrawn' and x + 10 <= px < x + 10 + len(rows) * item_width
                      and y <= py < y + strip_height and 0 <= index < len(rows))
        over_card = (card.state() != 'withdrawn' and
                     card.winfo_rootx() <= px < card.winfo_rootx() + card.winfo_width() and
                     card.winfo_rooty() <= py < card.winfo_rooty() + card.winfo_height())
        if over_strip:
            device = rows[index]
            update_card(device)
            card.update_idletasks()
            cx = min(max(x + index * item_width, x), x + max(0, root.winfo_width() - card.winfo_reqwidth()))
            cy = y - card.winfo_reqheight()
            card.geometry(f'{cx:+d}{cy:+d}')
            card.deiconify()
            hovered = device.get('id')
        elif not over_card:
            card.withdraw()
            hovered = None
        root.after(100, hover)

    def tick():
        nonlocal position
        if stopped.exists() or (parent and wait(parent, 0) == 0): root.quit(); return
        try:
            try:
                saved = json.loads(cache.with_name('taskbar-settings.json').read_text(encoding='utf-8'))
                value = saved.get('position', 1000)
                if type(value) is int:
                    position = max(0, min(8000, value))
            except (OSError, ValueError, AttributeError):
                pass
            data = json.loads(cache.read_text(encoding='utf-8'))
            devices.clear(); devices.update(model.update(data, time.time()))
            draw(); report()
        except Exception as exc: report(str(exc))
        root.after(1000, tick)

    try:
        tick(); hover(); root.mainloop()
    finally:
        if parent: close(parent)
        if stopped.exists(): stopped.unlink()
        root.destroy()


if __name__ == '__main__':
    try: main()
    except Exception as exc:
        if len(sys.argv) > 1:
            Path(sys.argv[1]).parent.joinpath('taskbar-status.json').write_text(
                json.dumps({'pid': os.getpid(), 'error': str(exc)}), encoding='utf-8')