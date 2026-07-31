#!/usr/bin/env bash
# ==========================================================================
#  Запуск меню USPEX на Linux / macOS.
#  Использование:  bash "НАЧАТЬ-ЗДЕСЬ.sh"   (или ./НАЧАТЬ-ЗДЕСЬ.sh после chmod +x)
# ==========================================================================
cd "$(dirname "$0")" || exit 1
export PYTHONUTF8=1

if command -v python3 >/dev/null 2>&1; then
    python3 -m uspex_wrapper menu
elif command -v python >/dev/null 2>&1; then
    python -m uspex_wrapper menu
else
    echo "[!] Python не найден. Установите Python 3.8+ (например: sudo apt install python3)."
    exit 1
fi
