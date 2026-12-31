-- The game's cosmic map, both worlds in the void: a right click with a whole world in view opens it, and a click on one
-- of them goes there. The pictures and where they light up are the client's own (WorldMapFrame.xml).

local _, ns = ...
local L = ns.L

local Cosmic = {}
ns.Cosmic = Cosmic

local Window, Look = ns.Window, ns.Look
local ART = "Interface\\WorldMap\\Cosmic\\Cosmic"
local WIDTH, HEIGHT = 1002, 668              -- of its picture, in 12 pieces of 256
-- each world's: its name, its button's left, top and side, and its light's width and height and how far that's middle is
-- from the button's
local WORLDS = {
	outland = { "Outland", 115, 90, 320, 856, 605, 176, 87 },
	azeroth = { "Azeroth", 593, 255, 366, 898, 647, -224, -104 },
}

local sheet = CreateFrame("Frame", nil, Window.area)
sheet:SetAllPoints(Window.area)
sheet:SetFrameLevel(ns.Layers.top + 1)
sheet:EnableMouse(true)                      -- (the wheel and the right button do nothing here)
sheet:EnableMouseWheel(true)
sheet:SetScript("OnMouseWheel", function() end)
sheet:Hide()
Cosmic.sheet = sheet
local dark = sheet:CreateTexture(nil, "BACKGROUND")
dark:SetTexture("Interface\\Buttons\\WHITE8X8")
dark:SetVertexColor(0.02, 0.02, 0.03)
dark:SetAllPoints(sheet)
local pieces, buttons = {}, {}
for i = 1, 12 do pieces[i] = sheet:CreateTexture(nil, "BORDER") end
Cosmic.pieces, Cosmic.buttons = pieces, buttons

local over = CreateFrame("Frame", nil, sheet)
over:SetAllPoints(sheet)
over:SetFrameLevel(ns.Layers.top + 4)
local title = over:CreateFontString(nil, "OVERLAY")
title:SetFont(Look.FONT, 26, "OUTLINE")
title:SetTextColor(1, 0.93, 0.76)
title:SetPoint("TOP", over, "TOP", 0, -14)
Cosmic.title = title

for world, at in pairs(WORLDS) do
	local b = CreateFrame("Button", nil, sheet)
	b:SetFrameLevel(ns.Layers.top + 2)
	b.light = sheet:CreateTexture(nil, "ARTWORK")
	b.light:SetBlendMode("ADD")
	b.light:Hide()
	b:SetScript("OnEnter", function()
		b.light:Show()
		title:SetText(L[at[1]])
	end)
	b:SetScript("OnLeave", function()
		b.light:Hide()
		title:SetText("")
	end)
	b:SetScript("OnClick", function() Window.ShowWorld(world) end)
	buttons[world] = b
end

-- all of it, as large as there's room for
local function Fit()
	local w, h = Window.view.w, Window.view.h
	local s = math.min(w / WIDTH, h / HEIGHT)
	local x, y = (w - WIDTH * s) / 2, (h - HEIGHT * s) / 2
	for i, tex in ipairs(pieces) do
		local col, row = (i - 1) % 4, math.floor((i - 1) / 4)
		-- (the last ones are only filled as far as the picture goes)
		local pw, ph = math.min(256, WIDTH - col * 256), math.min(256, HEIGHT - row * 256)
		tex:SetTexCoord(0, pw / 256, 0, ph / 256)
		Look.Size(tex, pw * s, ph * s)
		tex:ClearAllPoints()
		tex:SetPoint("TOPLEFT", sheet, "TOPLEFT", x + col * 256 * s, -y - row * 256 * s)
	end
	for world, at in pairs(WORLDS) do
		local b = buttons[world]
		Look.Size(b, at[4] * s)
		b:ClearAllPoints()
		b:SetPoint("TOPLEFT", sheet, "TOPLEFT", x + at[2] * s, -y - at[3] * s)
		Look.Size(b.light, at[5] * s, at[6] * s)
		b.light:ClearAllPoints()
		b.light:SetPoint("CENTER", b, "CENTER", at[7] * s, -at[8] * s)
	end
end

function Cosmic.IsOpen() return sheet:IsShown() and true or false end

function Cosmic.Open()
	if Cosmic.IsOpen() then return end
	ns.DungeonMap.Close()
	Look.NoTip()
	for i, tex in ipairs(pieces) do tex:SetTexture(ART .. i) end
	for world, at in pairs(WORLDS) do buttons[world].light:SetTexture(ART .. "-" .. at[1] .. "-Highlight") end
	title:SetText("")
	Fit()
	Window.canvas:Hide()
	ns.Info.over:Hide()
	sheet:Show()
end

function Cosmic.Close()
	if not Cosmic.IsOpen() then return end
	sheet:Hide()
	for _, b in pairs(buttons) do
		b.light:Hide()
		b.light:SetTexture(nil)
	end
	for _, tex in ipairs(pieces) do tex:SetTexture(nil) end      -- (their memory is the client's again)
	Window.canvas:Show()
	ns.Info.over:Show()
end

Window.OnGoing(Cosmic.Close)
Window.OnClosed(Cosmic.Close)
Window.OnChanged(function() if Cosmic.IsOpen() then Fit() end end)
