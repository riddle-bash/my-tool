@echo off

set "ROOT=C:\Users\haina\Workspace\eduhub"

wt.exe new-tab --title "EduHub API" -d "%ROOT%" cmd /k "pnpm --filter @eduhub/api dev" ; ^
new-tab --title "EduHub Worker" -d "%ROOT%" cmd /k "pnpm --filter @eduhub/worker dev" ; ^
new-tab --title "EduHub Web" -d "%ROOT%" cmd /k "pnpm --filter @eduhub/web dev" ; ^
new-tab --title "EduHub Admin" -d "%ROOT%" cmd /k "pnpm --filter @eduhub/admin exec next dev --port 3003"