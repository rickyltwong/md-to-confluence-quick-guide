#!/usr/bin/env bash
set -euo pipefail

VERSION="${MARK_VERSION:-15.3.0}"
OS="$(uname -s)"
ARCH="$(uname -m)"
INSTALL_DIR="${1:-/usr/local/bin}"

case "$ARCH" in
  x86_64) ARCH="x86_64" ;;
  aarch64|arm64) ARCH="arm64" ;;
  *) echo "Unsupported architecture: $ARCH" >&2; exit 1 ;;
esac

URL="https://github.com/kovetskiy/mark/releases/download/v${VERSION}/mark_${OS}_${ARCH}.tar.gz"
echo "Downloading mark ${VERSION} for ${OS}/${ARCH}..."
curl -sL "$URL" | tar xz -C /tmp mark
mkdir -p "$INSTALL_DIR"
mv /tmp/mark "$INSTALL_DIR/mark"
chmod +x "$INSTALL_DIR/mark"
echo "mark installed to $INSTALL_DIR/mark"
mark --version
