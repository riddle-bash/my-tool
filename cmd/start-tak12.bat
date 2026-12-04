@echo off

set "ROOT=C:\Users\haina\Workspace\tak12\src"

wt.exe new-tab --title "TAK12 API" -d "%ROOT%\CTH.QuizSystem.Web.Mvc" cmd /k "dotnet watch" ; ^
new-tab --title "TAK12 Frontend" -d "%ROOT%\EK12\ClientApp" cmd /k "yarn start demo" ; ^
new-tab --title "TAK12 Admin" -d "%ROOT%\AdminPanel" cmd /k "npm run dev"