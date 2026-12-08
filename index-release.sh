#!/bin/sh
# Run from any directory after building the architecture-independent package.
set -eu
archive=${1:?Usage: index-release.sh PATH_TO_TWIG_DEB}
test "$(dpkg-deb -f "$archive" Package)" = twig
test "$(dpkg-deb -f "$archive" Architecture)" = all
version=$(dpkg-deb -f "$archive" Version)
name=twig_${version}_all.deb
root=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
downloads="$root/docs/downloads"
signer=6AF1B019608CA9CCA7EA32E36AC65596E9E4F83D
signing_home=${GNUPGHOME:?Set GNUPGHOME to the ErdOS archive signing directory outside this checkout}
stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT
# Generate metadata separately so a signing error leaves the published index intact.
mkdir -p "$downloads"
cp -- "$archive" "$stage/$name"
cd "$stage"
apt-ftparchive packages "$name" > Packages
gzip -n -c Packages > Packages.gz
{
    echo 'Origin: Twig'
    echo 'Label: Twig'
    echo 'Architectures: amd64'
    echo 'Acquire-By-Hash: yes'
    echo "Date: $(LC_ALL=C date -Ru)"
    echo "Valid-Until: $(LC_ALL=C date -Ru -d '+30 days')"
    echo 'SHA256:'
    for file in Packages Packages.gz; do
        digest=$(sha256sum "$file" | cut -d ' ' -f 1)
        printf ' %s %s %s\n' "$digest" "$(wc -c < "$file")" "$file"
    done
} > Release
gpg --homedir "$signing_home" --batch --local-user "$signer" --digest-algo SHA256 --clearsign -o InRelease Release
gpg --homedir "$signing_home" --batch --local-user "$signer" --digest-algo SHA256 --armor --detach-sign -o Release.gpg Release
gpg --homedir "$signing_home" --verify InRelease
if test -e "$downloads/$name"; then
    cmp "$name" "$downloads/$name"
else
    install -m 0644 "$name" "$downloads/$name"
fi
for file in Packages Packages.gz; do
    digest=$(sha256sum "$file" | cut -d ' ' -f 1)
    install -Dm644 "$file" "$downloads/by-hash/SHA256/$digest"
done
for file in Packages Packages.gz Release Release.gpg InRelease; do
    install -m 0644 "$file" "$downloads/$file"
done
