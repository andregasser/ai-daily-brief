#!/usr/bin/env bash
# Never change the source checkout. A failed run leaves the last edition intact.
set -euo pipefail
cd "$(dirname "$0")/.."
root=$PWD
mode=${1:---preview}
case "$mode" in
  --preview|--local|--submit) ;;
  *) echo "Usage: $0 [--preview|--local|--submit]" >&2; exit 2 ;;
esac
unset OPENAI_API_KEY CODEX_API_KEY
export TZ="${BRIEF_TZ:-Europe/Zurich}"
date_key=$(date +%F)
state="${BRIEF_STATE_DIR:-$root/.ai-daily}"
export BRIEF_EVIDENCE_CACHE="$state/evidence.sqlite3"
export BRIEF_FEEDBACK_FILE="${BRIEF_FEEDBACK_FILE:-$state/feedback.json}"
export BRIEF_METRICS_DIR="$state/metrics"
output="$state/$date_key"
mkdir -p "$output"
exec 9>"$state/daily.lock"
flock -n 9 || { echo "Another daily run is active" >&2; exit 1; }
python=$(command -v python3)
if [[ $mode == --local && -f "$state/latest/briefings/$date_key-de.html" ]]; then
  "$python" "$state/latest/automation/validate_daily.py" "$date_key"
  echo "Local edition already generated"
  exit 0
fi
work=$(mktemp -d "$output/run.XXXXXXXX")
echo "Edition and diagnostics: $work"
if [[ $mode == --submit ]]; then
  remote=${BRIEF_REMOTE:-$(git remote get-url origin)}
  if [[ ${BRIEF_FRESH_CHECKOUT:-} == "$root" ]]; then
    # The container already fetched main to load this exact runner.
    cp -a "$root/." "$work/"
  else
    git clone --quiet --depth=1 --branch main --single-branch "$remote" "$work"
  fi
  candidate=$(git -C "$work" ls-remote origin "refs/heads/brief/$date_key")
  if [[ -n $candidate ]]; then
    echo "Candidate already submitted. Check GitHub Actions."
    exit 0
  fi
else
  # Local operation also works from the release archive, without .git or SSH.
  cp -a automation config .github assets *.html "$work/"
  source_dir="$root"
  if [[ $mode == --local && -d "$state/latest" ]]; then
    source_dir="$state/latest"
    cp -a "$source_dir/assets/illustrations/." "$work/assets/illustrations/"
  fi
  cp -a "$source_dir"/{briefings,weekly,data} "$work/"
fi
cd "$work"
if ! grep -q 'class Codex:' automation/generate_daily.py; then
  echo "The selected revision lacks the ChatGPT generator. Deploy the migration first." >&2
  exit 1
fi
if [[ -f briefings/$date_key-de.html ]]; then
  "$python" automation/validate_daily.py "$date_key"
  echo "Already published"
  exit 0
fi
if [[ -n ${BRIEF_RESUME:-} ]]; then
  if [[ $mode != --local || ! $BRIEF_RESUME =~ ^run[.][a-zA-Z0-9]{8}$ ]]; then
    echo "BRIEF_RESUME requires --local and a run.XXXXXXXX directory name" >&2
    exit 2
  fi
  "$python" automation/restore_checkpoint.py "$date_key" "$output/$BRIEF_RESUME/.ai-daily"
  if [[ ! -f .ai-daily/checkpoint-restored.json ]]; then
    echo "Cannot resume $BRIEF_RESUME for $date_key. Omit BRIEF_RESUME to start fresh." >&2
    exit 1
  fi
else
  "$python" automation/run_step.py prepare --timeout 120 -- "$python" automation/prepare_daily_context.py "$date_key"
fi
"$python" automation/run_step.py generate --timeout 1830 -- "$python" -u automation/generate_daily.py "$date_key"
"$python" automation/render_daily.py .ai-daily/daily-brief.json --date "$date_key" --approved
"$python" automation/validate_daily.py "$date_key"
if [[ $mode == --submit ]]; then
  git add briefings weekly data assets/illustrations
  git diff --cached --check
  git -c user.name="AI Daily Brief" -c user.email="ai-daily-brief@users.noreply.github.com" commit -m "chore(brief): publish AI Daily Brief $date_key"
  git push origin "HEAD:refs/heads/brief/$date_key"
elif [[ $mode == --local ]]; then
  ln -s "$date_key/${work##*/}" "$output/latest.${work##*/}"
  mv -Tf "$output/latest.${work##*/}" "$state/latest"
  echo "Local edition ready in $state/latest/"
fi
