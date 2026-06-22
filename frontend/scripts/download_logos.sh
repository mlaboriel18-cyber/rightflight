#!/usr/bin/env bash
# Download official-style airline logos (128px PNG) into public/images/logos/
set -eo pipefail
BASE="$(cd "$(dirname "$0")/.." && pwd)/public/images/logos"
UA="RightFlight/1.0"
mkdir -p "$BASE"

declare -A AIRLINES=(
  [delta]=DL [united]=UA [british]=BA [qatar]=QR [emirates]=EK
  [egyptair]=MS [american]=AA [lufthansa]=LH [airfrance]=AF
  [singapore]=SQ [turkish]=TK [etihad]=EY [klm]=KL [qantas]=QF
  [southwest]=WN [jetblue]=B6 [aircanada]=AC [cathay]=CX
)

for name in "${!AIRLINES[@]}"; do
  iata="${AIRLINES[$name]}"
  curl -fsSL -A "$UA" "https://images.kiwi.com/airlines/128/${iata}.png" -o "$BASE/${name}.png"
  echo "OK $name ($iata)"
done

echo "Downloaded $(ls -1 "$BASE"/*.png | wc -l | tr -d ' ') logos"
