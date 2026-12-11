/* Start HempCoin Testnet: runs hempcoin-qt.exe -testnet from the same folder. */
#define UNICODE
#define _UNICODE
#include <windows.h>
#include <wchar.h>

int WINAPI wWinMain(HINSTANCE h, HINSTANCE p, PWSTR args, int show)
{
    wchar_t dir[MAX_PATH], exe[MAX_PATH], cmd[MAX_PATH * 2 + 64];
    DWORD n = GetModuleFileNameW(NULL, dir, MAX_PATH);
    if (n == 0 || n >= MAX_PATH) return 1;
    wchar_t *slash = wcsrchr(dir, L'\\');
    if (slash) *slash = 0;
    swprintf(exe, MAX_PATH, L"%ls\\hempcoin-qt.exe", dir);
    if (GetFileAttributesW(exe) == INVALID_FILE_ATTRIBUTES) {
        MessageBoxW(NULL, L"hempcoin-qt.exe was not found.\n\nPut this file in the same folder as hempcoin-qt.exe.",
                    L"Start HempCoin Testnet", MB_OK | MB_ICONWARNING);
        return 2;
    }
    swprintf(cmd, sizeof(cmd) / sizeof(cmd[0]), L"\"%ls\" -testnet %ls", exe, args ? args : L"");
    STARTUPINFOW si = { sizeof(si) };
    PROCESS_INFORMATION pi;
    if (!CreateProcessW(exe, cmd, NULL, NULL, FALSE, 0, NULL, dir, &si, &pi)) {
        wchar_t msg[256];
        swprintf(msg, 256, L"Could not start hempcoin-qt.exe (error %lu).", GetLastError());
        MessageBoxW(NULL, msg, L"Start HempCoin Testnet", MB_OK | MB_ICONERROR);
        return 3;
    }
    CloseHandle(pi.hThread);
    CloseHandle(pi.hProcess);
    return 0;
}
