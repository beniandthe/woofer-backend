param()

$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$backendDir = Join-Path $repoRoot "backend"
$pythonExe = Join-Path $backendDir ".venv\\Scripts\\python.exe"

if (-not (Test-Path $pythonExe)) {
    throw "Backend virtualenv python was not found at $pythonExe"
}

Push-Location $backendDir
try {
    @'
from django.conf import settings
from adoption.models import Pet, PetAIEnrichment
from adoption.services.pet_ai_enrichment_service import PetAIEnrichmentService

visible_qs = Pet.objects.publicly_visible()
launch_visible = visible_qs.count()
eligible = visible_qs.exclude(raw_description__isnull=True).exclude(raw_description__exact="").count()
generated = PetAIEnrichment.objects.filter(generation_status=PetAIEnrichment.GenerationStatus.GENERATED).count()
approved = PetAIEnrichment.objects.filter(
    generation_status=PetAIEnrichment.GenerationStatus.GENERATED,
    review_status=PetAIEnrichment.ReviewStatus.APPROVED,
).count()

if getattr(settings, "OPENAI_API_KEY", ""):
    key_mask = "present"
else:
    key_mask = "missing"

print("Woofer OpenAI readiness")
print(f"  api_key: {key_mask}")
print(f"  ai_enrichment_enabled: {getattr(settings, 'WOOFER_AI_ENRICHMENT_ENABLED', False)}")
print(f"  ai_public_read_enabled: {getattr(settings, 'WOOFER_AI_PUBLIC_READ_ENABLED', False)}")
print(f"  model: {getattr(settings, 'WOOFER_AI_OPENAI_MODEL', '')}")
print(f"  reasoning_effort: {getattr(settings, 'WOOFER_AI_OPENAI_REASONING_EFFORT', '')}")
print(f"  prompt_version: {PetAIEnrichmentService.PROMPT_VERSION}")
print(f"  launch_visible_pets: {launch_visible}")
print(f"  eligible_launch_pets: {eligible}")
print(f"  generated_enrichments: {generated}")
print(f"  approved_enrichments: {approved}")
print("  next_step: .\\backend\\scripts\\generate_launch_market_ai.ps1")
'@ | & $pythonExe manage.py shell
}
finally {
    Pop-Location
}
