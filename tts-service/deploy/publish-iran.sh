#!/usr/bin/env bash
# Publish houshdan.ir's pages and a copy of the source to the Iran server.
# The app (and the TTS models) keep running on the German server; Iran serves the pages and assets itself.
# Run this from Git Bash after every deploy to Germany:
#   IR_KEY=/path/to/ir_key DE_KEY=/path/to/de_key bash deploy/publish-iran.sh
# The keys must have LF line endings and mode 600.
set -euo pipefail
cd "$(dirname "$0")/.."
: "${IR_KEY:?set IR_KEY}" "${DE_KEY:?set DE_KEY}"
DE=(ssh -i "$DE_KEY" -o IdentitiesOnly=yes -o BatchMode=yes root@91.98.112.80)
IR=(ssh -i "$IR_KEY" -p 3031 -o IdentitiesOnly=yes -o BatchMode=yes root@185.116.162.83)

# 1) render every page from the running app (page list = its sitemap)
"${DE[@]}" 'set -e; d=$(mktemp -d); mkdir -p $d/assets/fonts
get(){ curl -fsS -H "Host: houshdan.ir" "http://127.0.0.1:8080$1" -o "$d/$2"; }
get / index.html; get /robots.txt robots.txt; get /sitemap.xml sitemap.xml
for s in $(grep -o "<loc>https://houshdan.ir/[^<]*" $d/sitemap.xml | sed "s#<loc>https://houshdan.ir/##"); do get /$s $s.html; done
for a in theme.css theme.js og.png fonts/Vazirmatn.woff2; do get /assets/$a assets/$a; done
chmod -R u=rwX,go=rX $d; tar czf - -C $d .; rm -rf $d' > /tmp/houshdan-public.tgz

# 2) source copy without secrets
tar czf /tmp/houshdan-source.tgz --exclude='.env*' --exclude='__pycache__' .

# 3) swap both into place on the Iran server, keeping the previous version
for part in public source; do
  "${IR[@]}" "set -e; base=/var/www/houshdan; mkdir -p \$base; rm -rf \$base/$part.new; mkdir \$base/$part.new
    tar xzf - --no-same-owner -C \$base/$part.new
    rm -rf \$base/$part.old; [ -d \$base/$part ] && mv \$base/$part \$base/$part.old; mv \$base/$part.new \$base/$part" < /tmp/houshdan-$part.tgz
done
"${IR[@]}" 'chmod 755 /var/www/houshdan /var/www/houshdan/public; ls /var/www/houshdan/public'
rm -f /tmp/houshdan-public.tgz /tmp/houshdan-source.tgz
