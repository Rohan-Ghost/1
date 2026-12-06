# Zappora Production Device Farm - Three Project Architecture

**Account:** 343665659284 | **Region:** us-west-2 | **Target:** https://zappora.co

## Projects

| # | Project | Type | ARN |
|---|---------|------|-----|
| 1 | **zappora-prod-web** | TestGrid (Chrome, Firefox, Edge) | `testgrid-project:4092cb43-24af-447f-a1a4-56eab1bf3e7b` |
| 2 | **zappora-prod-android** | Device Farm (Android only) | `project:2837b275-db2a-4946-9f04-0ed0bbca438e` |
| 3 | **zappora-prod-ios** | Device Farm (iOS only) | `project:f61a7f15-0be1-448f-b0bb-11364ae267da` |

## Run Commands

```powershell
# One-time setup (creates all 3 projects)
.\scripts\setup-device-farm-production.ps1

# Run individually
.\scripts\run-device-farm-web-production.ps1      # Desktop + API (~25 min)
.\scripts\run-device-farm-android-production.ps1  # Schedule Android devices
.\scripts\run-device-farm-ios-production.ps1      # Schedule iOS devices

# Run all three
.\scripts\run-device-farm-production-all.ps1
```

## Test Coverage

### Web (161 checks per run)
- 14 API/backend health tests
- 49 UI tests x 3 browsers (Chrome, Firefox, Edge on Windows)

### Mobile (14 checks per device)
- Homepage, viewport, hero, generator form, redirect
- Pricing, preview, early access, login route
- Dashboard auth guard, login/signup pages, iOS modal fallback

## Fixes Applied (v2)

1. **Separate mobile `conftest.py`** - no desktop TestGrid/boto3 imports
2. **Appium 3 URL** - `http://127.0.0.1:4723` (no `/wd/hub`)
3. **Device Farm detection** - `DEVICEFARM_DEVICE_PLATFORM_NAME` (not `DEVICEFARM_APPIUM_URL`)
4. **CSS selectors** - `#id` instead of `By.ID` for Appium mobile web compatibility

## Latest Runs (2026-09-02)

| Platform | Run | Console |
|----------|-----|---------|
| Web | `prod-web-2026-09-02_130047` | **147/147 PASS** |
| Android v1 | `77ef7ce8-b773-4eaf-bddf-81edee991f63` | [Console](https://us-west-2.console.aws.amazon.com/devicefarm/home?region=us-west-2#/projects/2837b275-db2a-4946-9f04-0ed0bbca438e/runs/77ef7ce8-b773-4eaf-bddf-81edee991f63) |
| iOS v1 | `ce508dec-f242-459f-824e-db0dbd702e1a` | [Console](https://us-west-2.console.aws.amazon.com/devicefarm/home?region=us-west-2#/projects/f61a7f15-0be1-448f-b0bb-11364ae267da/runs/ce508dec-f242-459f-824e-db0dbd702e1a) |
| Android v2 | `zappora-prod-android-v2-locators` | Locator fix |
| iOS v2 | `zappora-prod-ios-v2-locators` | Locator fix |
