Set WshShell = CreateObject("WScript.Shell")
Set FSO = CreateObject("Scripting.FileSystemObject")
WshShell.CurrentDirectory = FSO.GetParentFolderName(WScript.ScriptFullName)

' Lancia Streamlit in background. --server.headless true impedisce a Streamlit di aprire una scheda extra da solo.
WshShell.Run ".\.venv\Scripts\python.exe -m streamlit run src\ui\dashboard.py --server.headless true", 0, False

' Attendi 3 secondi per dare tempo al server locale di accendersi
WScript.Sleep 3000

' Apri automaticamente una singola pagina web nel browser predefinito
WshShell.Run "http://localhost:8501"
