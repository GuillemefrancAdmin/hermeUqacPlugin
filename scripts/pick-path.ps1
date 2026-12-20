# Opens the Windows Explorer-style dialog (with an address bar) on top of every window and prints the full
# path the user chose: a folder (-Mode folder) or a file (-Mode file). Prints nothing when the user cancels.
# Used by the uqac_project tool, actions pick_folder and pick_file.
param(
    [ValidateSet("folder", "file")][string]$Mode = "folder",
    [string]$Title = "",
    [string]$Start = ""
)
$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

Add-Type -ReferencedAssemblies System.Windows.Forms -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
using System.Windows.Forms;

public static class UqacPathPicker {
    [ComImport, Guid("DC1C5A9C-E88A-4dde-A5A1-60F82A20AEF7")] class FileOpenDialogCom {}

    // IFileOpenDialog vtable, in order (IModalWindow, then IFileDialog). Methods never called keep their slot only.
    [ComImport, Guid("42f85136-db7e-439c-85f1-e4075d135fc8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IFileOpenDialog {
        [PreserveSig] int Show(IntPtr owner);
        void SetFileTypes(); void SetFileTypeIndex(); void GetFileTypeIndex(); void Advise(); void Unadvise();
        void SetOptions(uint fos);
        void GetOptions(out uint fos);
        void SetDefaultFolder(IShellItem item);
        void SetFolder(IShellItem item);
        void GetFolder(); void GetCurrentSelection(); void SetFileName(); void GetFileName();
        void SetTitle([MarshalAs(UnmanagedType.LPWStr)] string title);
        void SetOkButtonLabel([MarshalAs(UnmanagedType.LPWStr)] string label);
        void SetFileNameLabel();
        void GetResult(out IShellItem item);
    }

    [ComImport, Guid("43826D1E-E718-42EE-BC55-A1E261C37BFE"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IShellItem {
        void BindToHandler(); void GetParent();
        void GetDisplayName(uint sigdn, [MarshalAs(UnmanagedType.LPWStr)] out string name);
    }

    [DllImport("shell32.dll", CharSet = CharSet.Unicode, PreserveSig = false)]
    static extern void SHCreateItemFromParsingName(string path, IntPtr bc, [MarshalAs(UnmanagedType.LPStruct)] Guid riid,
                                                   out IShellItem item);

    const uint FOS_PICKFOLDERS = 0x20, FOS_FORCEFILESYSTEM = 0x40, FOS_PATHMUSTEXIST = 0x800, FOS_FILEMUSTEXIST = 0x1000;
    const uint SIGDN_FILESYSPATH = 0x80058000;

    public static string Pick(bool folder, string title, string start) {
        // An invisible top-most owner, so the dialog opens in front of Hermes Desktop, not behind it.
        using (var owner = new Form { TopMost = true, ShowInTaskbar = false, Opacity = 0,
                                      StartPosition = FormStartPosition.CenterScreen, Width = 1, Height = 1 }) {
            owner.Show();
            owner.Activate();
            var dialog = (IFileOpenDialog)new FileOpenDialogCom();
            uint options;
            dialog.GetOptions(out options);
            options |= FOS_FORCEFILESYSTEM | FOS_PATHMUSTEXIST | (folder ? FOS_PICKFOLDERS : FOS_FILEMUSTEXIST);
            dialog.SetOptions(options);
            dialog.SetTitle(title);
            dialog.SetOkButtonLabel(folder ? "Choisir ce dossier" : "Ouvrir");
            if (!string.IsNullOrEmpty(start) && System.IO.Directory.Exists(start)) {
                try {  // the shell wants backslashes; a start folder it still refuses only loses the start folder
                    IShellItem startItem;
                    SHCreateItemFromParsingName(System.IO.Path.GetFullPath(start), IntPtr.Zero,
                                                typeof(IShellItem).GUID, out startItem);
                    dialog.SetFolder(startItem);
                } catch (ArgumentException) {}
            }
            if (dialog.Show(owner.Handle) != 0) return "";  // cancelled (or closed)
            IShellItem result;
            dialog.GetResult(out result);
            string path;
            result.GetDisplayName(SIGDN_FILESYSPATH, out path);
            return path;
        }
    }
}
"@

if (-not $Title) { $Title = if ($Mode -eq "folder") { "Choisir un dossier" } else { "Choisir un fichier" } }
if ($Start -and (Test-Path -LiteralPath $Start -PathType Leaf)) { $Start = Split-Path -Parent $Start }
if (-not $Start) { $Start = [Environment]::GetFolderPath("MyDocuments") }
$path = [UqacPathPicker]::Pick($Mode -eq "folder", $Title, $Start)
if ($path) { [Console]::Out.Write($path) }
