-- The ways to the settings from outside the map: a button by the minimap, which can be dragged round it, and a page in the
-- game's Interface options, under AddOns.

local _, ns = ...
local L = ns.L

local Access = {}
ns.Access = Access

local Look = ns.Look
local OUT = 10                               -- px from the minimap's edge to the button's middle
local kept = {}

--------------------------------------------------------------------------------
-- by the minimap
--------------------------------------------------------------------------------
local b = CreateFrame("Button", "OpenMapMinimapButton", Minimap)
Access.button = b
b:SetFrameStrata("MEDIUM")
b:SetFrameLevel(Minimap:GetFrameLevel() + 8)
b:SetClampedToScreen(true)
b:RegisterForClicks("LeftButtonUp", "RightButtonUp")
b:RegisterForDrag("LeftButton")
b.icon = b:CreateTexture(nil, "ARTWORK")
Look.SetIcon(b.icon, Look.OPENMAP)
b.icon:SetPoint("CENTER", b, "CENTER", 0, 0)
local ground = b:CreateTexture(nil, "BACKGROUND")
ground:SetTexture("Interface\\Minimap\\UI-Minimap-Background")
Look.Size(ground, 24)
ground:SetPoint("CENTER", b, "CENTER", 0, 0)
local ring = b:CreateTexture(nil, "OVERLAY")
ring:SetTexture("Interface\\Minimap\\MiniMap-TrackingBorder")
ring:SetVertexColor(1, 0.78, 0.55)           -- (Forever's copper)
Look.Size(ring, 53)
ring:SetPoint("TOPLEFT", b, "TOPLEFT", 0, 0)
b:SetHighlightTexture("Interface\\Minimap\\UI-Minimap-ZoomButton-Highlight", "ADD")
Look.Backdrop(b)
Look.Dress(function(dark)
	Look.Size(b, dark and 24 or 31)
	Look.Size(b.icon, dark and 22 or 19)
	Look.Show(ring, not dark)
	Look.Show(ground, not dark)
	Look.Faces(b, not dark)
end)

-- where it goes, at that angle from the minimap's middle; round a square one (ElvUI's, say) along its sides
local function Put()
	local angle = ns.IsNumber(kept.angle, -7, 7) and kept.angle or 3.6
	local x, y = math.cos(angle), math.sin(angle)
	local w, h = Minimap:GetWidth() / 2 + OUT, Minimap:GetHeight() / 2 + OUT
	if GetMinimapShape and GetMinimapShape() == "SQUARE" then
		local far = math.max(math.abs(x), math.abs(y))
		x, y = x / far, y / far
	end
	b:ClearAllPoints()
	b:SetPoint("CENTER", Minimap, "CENTER", x * w, y * h)
end
Access.Put = Put

local function Follow()
	local x, y = GetCursorPosition()
	local s = Minimap:GetEffectiveScale()
	local mx, my = Minimap:GetCenter()
	kept.angle = math.atan2(y / s - my, x / s - mx)
	Put()
end
b:SetScript("OnDragStart", function()
	Look.NoTip()
	b:SetScript("OnUpdate", Follow)
end)
b:SetScript("OnDragStop", function() b:SetScript("OnUpdate", nil) end)
b:SetScript("OnHide", function() b:SetScript("OnUpdate", nil) end)
b:SetScript("OnClick", function() ns.Panel.SetOpen(not ns.Panel.menu:IsShown()) end)
b:SetScript("OnEnter", function()
	if Look.IsDark() then b:SetBackdropBorderColor(unpack(Look.ACCENT)) end
	Look.Tip(b, "ANCHOR_LEFT", "OpenMap", Look.Keys(L["Click: open the settings"]), Look.Keys(L["Drag: move this button"]))
end)
b:SetScript("OnLeave", function()
	if Look.IsDark() then b:SetBackdropBorderColor(0, 0, 0, 1) end
	Look.NoTip()
end)

local function Update() Look.Show(b, ns.Get("minimapButton")) end
ns.OnSetting("minimapButton", Update)
ns.OnLoaded(function()
	kept = ns.Kept("minimap")
	Update()
	Put()
end)
-- (another addon may have given the minimap its shape and size since)
local events = CreateFrame("Frame")
events:RegisterEvent("PLAYER_ENTERING_WORLD")
events:SetScript("OnEvent", Put)

--------------------------------------------------------------------------------
-- in the game's Interface options
--------------------------------------------------------------------------------
local page = CreateFrame("Frame", "OpenMapOptions", UIParent)
page:Hide()
page.name = "OpenMap"
Access.page = page
local title = Look.Text(page, "GameFontNormalLarge", "OpenMap")
title:SetPoint("TOPLEFT", page, "TOPLEFT", 16, -16)
local what = Look.Text(page, "GameFontHighlight", L["OpenMap's settings have a window of their own."])
what:SetPoint("TOPLEFT", title, "BOTTOMLEFT", 0, -10)
page.open = ns.Window.Button(page, L["Open the settings"], function()
	-- (closing the options brings the game's menu back, if they were opened from it)
	HideUIPanel(InterfaceOptionsFrame)
	HideUIPanel(GameMenuFrame)
	ns.Panel.SetOpen(true)
end)
page.open:SetPoint("TOPLEFT", what, "BOTTOMLEFT", 0, -12)
InterfaceOptions_AddCategory(page)
