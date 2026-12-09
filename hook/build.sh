#!/bin/bash
# Build our winmm.dll (system winmm proxy + runtime EXE patches + data file redirect) -> ../build/WINMM.DLL.
# Generated inputs in ../build: proxy.h + winmm.def (mkproxy.py), patches.h (tools/patchgen.py; empty if
# missing). Needs clang, lld-link, llvm-dlltool, python3.
set -e
cd "$(dirname "$0")"
B=../build; mkdir -p $B
python3 mkproxy.py winmm_exports.txt $B
[ -f $B/patches.h ] || printf 'static u8 BLOB[1];\n#define NPATCHES 0u\nstatic const struct patch PATCHES[1];\n' > $B/patches.h
printf 'LIBRARY KERNEL32.dll\nEXPORTS\nGetModuleFileNameA@12\nCreateFileA@28\nWriteFile@20\nGetFileAttributesA@4\nVirtualProtect@16\nFlushInstructionCache@12\nGetCurrentProcess@0\nReadFile@20\nGetFileSize@8\nCloseHandle@4\nCreateDirectoryA@8\nMoveFileExA@12\nDeleteFileA@4\nVirtualAlloc@16\nVirtualFree@12\nSetFilePointer@16\nLoadLibraryA@4\nGetProcAddress@8\nGetSystemDirectoryA@8\n' > $B/kernel32.def
llvm-dlltool -m i386 -k -d $B/kernel32.def -l $B/kernel32.lib
CC="clang --target=i686-pc-windows-msvc $HOOK_CFLAGS -O2 -ffreestanding -fno-builtin -nostdlib -Wall -I$B"
OBJ=""
for f in main log exepatch datafiles text wrap sentence names; do $CC -c $f.c -o $B/$f.o; OBJ="$OBJ $B/$f.o"; done
lld-link /dll /nodefaultlib /entry:DllMain /machine:x86 /out:$B/WINMM.DLL /def:$B/winmm.def $OBJ $B/kernel32.lib
echo built $B/WINMM.DLL
