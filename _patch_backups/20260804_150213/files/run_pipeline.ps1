param(
    [double]$Threshold = 0.85,
    [string]$BaselineModel = "",
    [string]$PhoBertModel = "",
    [switch]$Replace
)

$ErrorActionPreference = "Stop"
$arguments = @("scripts\run_integration_pipeline.py", "--threshold", "$Threshold")
if ($BaselineModel) { $arguments += @("--baseline-model", $BaselineModel) }
if ($PhoBertModel) { $arguments += @("--phobert-model", $PhoBertModel) }
if ($Replace) { $arguments += "--replace" }
python @arguments
