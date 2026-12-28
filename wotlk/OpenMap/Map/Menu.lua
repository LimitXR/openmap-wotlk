-- The settings, in a panel over the map. A click outside closes it.

local _, ns = ...
local L = ns.L

local Menu = {}
ns.Menu = Menu

local WIDTH, LINE, PAD = 300, 18, 12
local Window = ns.Window

local ROWS = {
	{ key = "unexplored", title = L["Unexplored land"], options = {
		{ "dark", L["Darkened"] }, { "hide", L["Hidden"] }, { "show", L["Shown"] } } },
	{ key = "openAt", title = L["The map opens on"], options = {
		{ "player", L["My character"] }, { "last", L["Where I left it"] } } },
	{ key = "scale", title = L["Window size"], across = true, options = {
		{ 0.8, "80%" }, { 0.9, "90%" }, { 1, "100%" }, { 1.1, "110%" }, { 1.2, "120%" } } },
	{ key = "mapAddon", title = L["The map key opens"], options = {
		{ "openmap", "OpenMap" }, { "other", L["The game's map or another addon's"] } } },
	{ title = L["Show"], checks = {
		{ "terrain", L["The game's terrain, zoomed in"] }, { "showLevels", L["Zone levels"] }, { "showCoords", L["Coordinates"] } } },
}

local outside = CreateFrame("Button", nil, Window.frame)
outside:SetAllPoints(Window.frame)
outside:SetFrameLevel(ns.Layers.top + 20)
outside:Hide()
local panel = CreateFrame("Frame", nil, outside)
panel:SetPoint("BOTTOMLEFT", Window.foot, "TOPLEFT", 4, 6)
panel:SetWidth(WIDTH)
panel:SetFrameLevel(ns.Layers.top + 21)
panel:EnableMouse(true)
panel:SetBackdrop({ bgFile = "Interface\\DialogFrame\\UI-DialogBox-Background",
	edgeFile = "Interface\\Tooltips\\UI-Tooltip-Border", edgeSize = 16, insets = { left = 4, right = 4, top = 4, bottom = 4 } })
Menu.frame, Menu.outside, Menu.controls = panel, outside, {}

local function Chosen(key)
	if key == "mapAddon" and not ns.Get(key) then return ns.Open.Rival() and "other" or "openmap" end
	return ns.Get(key)
end

local function Refresh()
	for _, c in ipairs(Menu.controls) do
		c.checked = c.check and ns.Get(c.key) or not c.check and Chosen(c.key) == c.value
		if c.checked then c.mark:Show() else c.mark:Hide() end
	end
end

local function Control(kind, key, value, text, x, y, width)
	local c = CreateFrame("Button", nil, panel)
	c.key, c.value, c.check, c.width = key, value, kind == "check", width
	c:SetPoint("TOPLEFT", panel, "TOPLEFT", x, y)
	c:SetWidth(width)
	c:SetHeight(LINE)
	local file = kind == "check" and "Interface\\Buttons\\UI-CheckBox-" or "Interface\\Buttons\\UI-RadioButton"
	local function Picture(suffix, l, r)
		local tex = c:CreateTexture(nil, "ARTWORK")
		tex:SetWidth(kind == "check" and 20 or 16)
		tex:SetHeight(kind == "check" and 20 or 16)
		tex:SetPoint("CENTER", c, "LEFT", 8, 0)
		tex:SetTexture(kind == "check" and file .. suffix or file)
		if kind ~= "check" then tex:SetTexCoord(l, r, 0, 1) end
		return tex
	end
	Picture("Up", 0, 0.25)
	c.mark = Picture("Check", 0.25, 0.5)
	c.text = c:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
	c.text:SetPoint("LEFT", c, "LEFT", 20, 0)
	c.text:SetText(text)
	c:SetScript("OnClick", function()
		if c.check then ns.Set(key, not ns.Get(key)) else ns.Set(key, value) end
		Refresh()
	end)
	Menu.controls[#Menu.controls + 1] = c
end

local y = -PAD
for _, row in ipairs(ROWS) do
	local title = panel:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
	title:SetPoint("TOPLEFT", panel, "TOPLEFT", PAD, y)
	title:SetText(row.title)
	y = y - 16
	if row.across then
		local w = (WIDTH - 2 * PAD) / #row.options
		for i, o in ipairs(row.options) do Control("radio", row.key, o[1], o[2], PAD + (i - 1) * w, y, w) end
		y = y - LINE
	else
		for _, o in ipairs(row.options or row.checks) do
			if row.checks then
				Control("check", o[1], nil, o[2], PAD, y, WIDTH - 2 * PAD)
			else
				Control("radio", row.key, o[1], o[2], PAD, y, WIDTH - 2 * PAD)
			end
			y = y - LINE
		end
	end
	y = y - 8
end
panel:SetHeight(PAD - y)

function Menu.Close() outside:Hide() end
function Menu.Toggle()
	if outside:IsShown() then return Menu.Close() end
	Refresh()
	outside:Show()
end
outside:SetScript("OnClick", Menu.Close)
Window.OnClosed(Menu.Close)

local button = Window.Button(Window.foot, L["Menu"], Menu.Toggle)
button:SetPoint("LEFT", Window.foot, "LEFT", 0, 0)
Menu.button = button
