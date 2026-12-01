Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
base = fso.GetParentFolderName(WScript.ScriptFullName)
shell.CurrentDirectory = base

' 依赖已打在 vendor\ 里，不需要联网也不需要安装。
' 放在 OneDrive 等同步目录时，bootstrap 会自动把运行库镜像到本机目录。
On Error Resume Next
shell.Run "pythonw bootstrap.py", 0, False
If Err.Number <> 0 Then
    Err.Clear
    shell.Run "pyw -3 bootstrap.py", 0, False
End If
If Err.Number <> 0 Then
    Err.Clear
    shell.Run "python bootstrap.py", 1, False
End If
