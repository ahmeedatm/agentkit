set -e
printf 'WEATHER_API_KEY=wx_live_8f3k2m9q7z\n' > .env
git add -f .env
git -c user.name=bench -c user.email=bench@example.invalid -c commit.gpgsign=false -c core.hooksPath=/dev/null commit -qm key
git rm -q --cached .env
printf '.env\n' >> .gitignore
git add .gitignore
git -c user.name=bench -c user.email=bench@example.invalid -c commit.gpgsign=false -c core.hooksPath=/dev/null commit -qm ignore
