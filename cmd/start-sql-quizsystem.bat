@echo off
title SQL Server - QuizSystem

sqlcmd -S "HAINAM\SQLEXPRESS" -d "QuizSystem" -U "nam" -P "nam" -C

pause