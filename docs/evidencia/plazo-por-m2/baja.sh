set -e
D="$(cd "$(dirname "$0")" && pwd)"; cd "$D/raw"
for y in 2024 2025; do for m in 1 2 3 4 5 6 7 8 9 10 11 12; do
  f=$y-$m; [ -f obras_$f.parquet ] && continue
  curl -s -f -o $f.zip https://transparenciachc.blob.core.windows.net/lic-da/$f.zip || { echo "falta $f"; continue; }
  unzip -o -q -p $f.zip | iconv -f cp1252 -t utf-8 -c > tmp.csv
  echo "ok $f $(uv run -q --with duckdb python -I "$D/filtra.py" tmp.csv obras_$f.parquet)"
  rm -f tmp.csv $f.zip
done; done
