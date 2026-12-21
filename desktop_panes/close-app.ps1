# Ask Hermes Desktop to quit normally, so it records a clean exit (no « Hermes didn't close normally » notice).
# Used by restart.cjs before it turns plugin panes on.
#
# A Hermes window hides in the tray when closed, unless Windows is ending the session: then it really closes,
# and with no window left the app quits through its normal path (before-quit), which marks the run clean.
# So each Hermes window gets WM_QUERYENDSESSION, then WM_CLOSE. Prints how many windows were asked.
param([Parameter(Mandatory = $true)][string]$ProcessIds)
$ErrorActionPreference = "Stop"

Add-Type -TypeDefinition @"
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Text;

public static class UqacCloseApp {
    delegate bool EnumProc(IntPtr hwnd, IntPtr lparam);
    [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc cb, IntPtr lparam);
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr hwnd, out uint pid);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetClassName(IntPtr hwnd, StringBuilder s, int n);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetWindowText(IntPtr hwnd, StringBuilder s, int n);
    [DllImport("user32.dll")] static extern IntPtr SendMessageTimeout(IntPtr hwnd, uint msg, IntPtr w, IntPtr l,
                                                                      uint flags, uint timeout, out IntPtr result);
    [DllImport("user32.dll")] static extern bool PostMessage(IntPtr hwnd, uint msg, IntPtr w, IntPtr l);

    const uint WM_QUERYENDSESSION = 0x0011, WM_CLOSE = 0x0010, SMTO_ABORTIFHUNG = 0x0002;
    const int ENDSESSION_CLOSEAPP = 0x1;

    public static int Close(uint[] pids) {
        var wanted = new HashSet<uint>(pids);
        var windows = new List<IntPtr>();
        EnumWindows((hwnd, _) => {
            uint pid;
            GetWindowThreadProcessId(hwnd, out pid);
            if (!wanted.Contains(pid)) return true;
            var cls = new StringBuilder(256);
            var title = new StringBuilder(256);
            GetClassName(hwnd, cls, cls.Capacity);
            GetWindowText(hwnd, title, title.Capacity);
            // The app's own windows (visible, or hidden in the tray); not Chromium's internal ones.
            if (cls.ToString() == "Chrome_WidgetWin_1" && title.Length > 0) windows.Add(hwnd);
            return true;
        }, IntPtr.Zero);
        foreach (var hwnd in windows) {
            IntPtr result;
            SendMessageTimeout(hwnd, WM_QUERYENDSESSION, IntPtr.Zero, (IntPtr)ENDSESSION_CLOSEAPP,
                               SMTO_ABORTIFHUNG, 5000, out result);
            PostMessage(hwnd, WM_CLOSE, IntPtr.Zero, IntPtr.Zero);
        }
        return windows.Count;
    }
}
"@

$ids = $ProcessIds -split "," | Where-Object { $_ -match '^\d+$' } | ForEach-Object { [uint32]$_ }
[Console]::Out.Write([UqacCloseApp]::Close([uint32[]]$ids))
