permissions:
  contents: write

name: Aggiorna Playlist M3U Italia

on:
  push:
    branches: [main]
    paths:
      - 'generate_*.py'
      - 'update_logos.py'
      - '.github/workflows/update_m3u.yml'
  schedule:
    - cron: '23 * * * *'
  workflow_dispatch:
    inputs:
      forza_commit:
        description: 'Forza il commit anche se i canali non sono cambiati'
        required: false
        default: false
        type: boolean

concurrency:
  group: update-m3u-playlist
  cancel-in-progress: false

jobs:
  extract:
    runs-on: ubuntu-latest

    steps:
      - name: Checkout repository
        uses: actions/checkout@v4
        with:
          persist-credentials: true
          fetch-depth: 2

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'

      - name: Install dependencies
        run: |
          python -m pip install --upgrade pip
          pip install playwright requests beautifulsoup4
          playwright install --with-deps chromium

      - name: Run Scripts
        run: |
          set +e
          for script in generate_m3u.py generate_sport.py generate_dlhd.py; do
            echo "=== Avvio $script ==="
            python "$script" || echo "ERRORE in $script"
          done

      - name: Aggiorna loghi e unisci Lista.m3u
        run: |
          if [ -f update_logos.py ]; then
            python update_logos.py
          fi

      - name: Controllo integrità liste
        run: |
          for f in italia.m3u sport.m3u dlhd.m3u Lista.m3u; do
            if [ -f "$f" ]; then
              lines=$(wc -l < "$f")
              echo "$f: $lines righe"
              if [ "$lines" -lt 5 ]; then
                echo "ATTENZIONE: $f sembra vuoto o incompleto, ripristino da HEAD se presente"
                git checkout -- "$f" 2>/dev/null || true
              fi
            fi
          done

      - name: Commit and push
        run: |
          git config --global user.name 'github-actions[bot]'
          git config --global user.email '41898282+github-actions[bot]@users.noreply.github.com'
          git add -A '*.m3u' 'debug*.txt'
          git fetch origin "${GITHUB_REF_NAME}"
          git rebase "origin/${GITHUB_REF_NAME}" --autostash || true
          if ! git diff --staged --quiet; then
            git commit -m "Update liste - $(date '+%Y-%m-%d %H:%M:%S')"
            git push origin "HEAD:${GITHUB_REF_NAME}"
          elif [ "${{ inputs.forza_commit }}" = "true" ]; then
            git commit --allow-empty -m "Forza update liste - $(date '+%Y-%m-%d %H:%M:%S')"
            git push origin "HEAD:${GITHUB_REF_NAME}"
          else
            echo "Nessuna modifica da committare"
          fi
