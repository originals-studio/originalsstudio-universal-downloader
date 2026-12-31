#!/bin/bash
cd "$(dirname "$0")" || exit 1
bash "app/install/install.sh"
echo; read -r -p "กด Enter เพื่อปิดหน้าต่างนี้ " _
