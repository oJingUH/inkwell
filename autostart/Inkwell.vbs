' Inkwell dashboard - Startup launcher.
' Runs run-hidden.cmd beside this script's project folder with a hidden console.
' install-autostart.cmd copies this file to the Windows Startup folder.
Option Explicit
Dim sh, fso, here, root, cmd
Set sh = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
here = fso.GetParentFolderName(WScript.ScriptFullName)
' The Startup-folder copy sits in ...\Startup; the repo copy sits in <repo>\autostart. Look for the repo:
root = fso.GetParentFolderName(here)
If Not fso.FileExists(root & "\run-hidden.cmd") Then root = "C:\Users\Rubixcube\repos\inkwell"
cmd = "cmd /c """ & root & "\run-hidden.cmd"""
sh.Run cmd, 0, False
