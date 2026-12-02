#!/bin/bash
# A separate solver image, not the benchmark authors' Codex runtime.
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
mirror=https://mirrors.tuna.tsinghua.edu.cn/ubuntu
apt-get -o Dir::Etc::sourcelist=/tmp/officeval.sources -o Dir::Etc::sourceparts=- install -y --no-install-recommends debootstrap
root=$(mktemp -d /var/tmp/officeval-root.XXXXXX)
debootstrap --arch=amd64 --variant=minbase --components=main,universe --include=ca-certificates,python3,python3-docx,python3-openpyxl,python3-xlsxwriter,python3-typing-extensions,python3-pil,python3-lxml,python3-reportlab,poppler-utils,libreoffice-writer,libreoffice-calc,libreoffice-impress,fonts-noto-cjk noble "$root" "$mirror"
python3 -m zipfile -e outputs/officeval-full-20261123/wheels/python_pptx-1.0.2-py3-none-any.whl "$root/usr/lib/python3/dist-packages"
chroot "$root" apt-get clean
tar -C "$root" --exclude=./dev --exclude=./sys --exclude=./proc -cf - . | docker import - officeval-lab:noble-v1
docker run --rm --network none --user 65534:65534 officeval-lab:noble-v1 python3 -c 'import docx,openpyxl,pptx,lxml; print("Office libraries OK")'
