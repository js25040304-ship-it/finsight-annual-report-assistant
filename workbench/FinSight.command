#!/bin/zsh
root="${0:A:h:h}"
if [[ ! -f "$root/workbench/research.py" ]]; then
    root="$HOME/Desktop/finsight-annual-report-assistant"
fi
cd "$root" || exit 1
if [[ ! -x .venv/bin/python || ! -f workbench/research.py || ! -f workbench/FinSight.html ]]; then
    echo "找不到 FinSight 项目、Python 环境或工作台页面，请检查 $root"
    exit 1
fi
exec .venv/bin/python workbench/research.py
