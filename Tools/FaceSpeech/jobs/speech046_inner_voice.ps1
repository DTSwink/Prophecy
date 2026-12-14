# ElevenLabs: listener inner-voice clips (variants A murmurs, B monologue), ~1000 characters total
$ErrorActionPreference = 'Continue'
Set-Location 'C:\Users\singerie\Documents\Unreal Projects\Prophecy'
$py = 'C:/Users/singerie/Documents/Cursor/stepper/.tools/python310/python.exe'
& $py -u Tools/Speech/el_generate.py Saved/SpeechMHA/listen/listen_inner_A.json --max-chars 500
& $py -u Tools/Speech/el_generate.py Saved/SpeechMHA/listen/listen_inner_B.json --max-chars 700
Get-ChildItem Saved/Speech/listen_inner_A/v4, Saved/Speech/listen_inner_B/v4 -Filter *.mp3 | Measure-Object | ForEach-Object { "mp3 files: $($_.Count)" }
exit 0
