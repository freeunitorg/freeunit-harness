# Quest: WSL, a Linux inside Windows

English · [Русский](wsl.ru.md) · [Español](wsl.es.md) · [Deutsch](wsl.de.md) · [Français](wsl.fr.md) · [Українська](wsl.uk.md)

[All tools](README.md)

Most servers of the world run on Linux, and FreeUnit does too. WSL gives you a real Linux in
a window of your Windows. Your Windows stays as it is. This quest is for Windows only.

## Maybe you have it already

In PowerShell:

```powershell
wsl --list --verbose
```

A line with `Ubuntu` and `2` in the column `VERSION` means yes: go to [Try it](#try-it).

## Install

You need Windows 11, or Windows 10 version 2004 or later. Docker Desktop, if you want it
later, asks for a newer one: Windows 11 23H2 or Windows 10 22H2.

1. Open the Start menu, type `PowerShell`, choose **Run as administrator**.
2. Type:

   ```powershell
   wsl --install
   ```

3. Restart the computer.
4. Open **Ubuntu** from the Start menu. It asks for a new user name and a password. This
   is a user of the Linux only, it has nothing to do with your Windows password. While you type
   the password, you see nothing. That is normal. Remember it: `sudo` will ask for it.

## Try it

In the Ubuntu window:

```sh
cat /etc/os-release
cd ~
pwd
```

The first command says which Linux this is. The last one shows your home folder, such as
`/home/anna`. Keep your projects there: work under `/mnt/c`, the disk of Windows, is slower.

**Done when** `wsl --list --verbose` in PowerShell shows Ubuntu with version 2, and Ubuntu
tells you its name.

*Easier:* the Ubuntu window opens.
*Harder:* type `explorer.exe .` in Ubuntu and see your Linux folder in a Windows window.

## If something goes wrong

| You see | Do this |
|---|---|
| Error `0x80370102`, or a word about virtualization | Turn on virtualization in the BIOS or UEFI of the computer. The name of the setting differs: *VT-x*, *SVM*, *Virtualization*. |
| The help text of `wsl` instead of an installation | WSL is there, but no Linux: `wsl --install -d Ubuntu`. |
| Version `1` | `wsl --set-version Ubuntu 2` |
| You forgot the Linux password | In PowerShell: `wsl -u root`, then `passwd` and your Linux user name. |

**Next:** [git](git.md), the part for Ubuntu.

*Steps from: [learn.microsoft.com](https://learn.microsoft.com/en-us/windows/wsl/install).*
