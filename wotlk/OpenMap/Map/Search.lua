-- Finding a zone, city, dungeon or raid by name, and the player.

local _, ns = ...
local L = ns.L

local Search = {}
ns.Search = Search

local MOST = 8
local KINDS = { city = L["city"], dungeon = L["dungeon"], raid = L["raid"] }     -- (said beside the name; a zone's isn't)
local PULSE, PULSE_SIZE = 2.4, 90            -- how long a found place is pointed out, and its ring's px at the widest

-- letters with and without accents are the same, as are capitals (Lua 5.1 knows neither past ASCII)
local PLAIN = { ["á"] = "a", ["é"] = "e", ["í"] = "i", ["ó"] = "o", ["ú"] = "u", ["ü"] = "u", ["ñ"] = "n",
	["Á"] = "a", ["É"] = "e", ["Í"] = "i", ["Ó"] = "o", ["Ú"] = "u", ["Ü"] = "u", ["Ñ"] = "n" }
local function Plain(text)
	return (text:gsub("[\195][\128-\191]", PLAIN):lower():gsub("^%s+", ""):gsub("%s+$", ""))
end

-- the zones, cities, dungeons and raids whose name has the text in it: those it begins first
function Search.Find(text)
	local out, want = {}, Plain(text or "")
	if want == "" then return out end
	for _, list in ipairs({ ns.Zones, ns.Lands }) do
		for file in pairs(list) do
			local name = ns.Geometry.Name(file)
			local at = Plain(name):find(want, 1, true)
			if at then
				local x0, y0, x1, y1 = ns.Geometry.Rect(file)
				out[#out + 1] = { file = file, name = name, kind = ns.Cities[file] and "city" or "zone", first = at == 1,
					x = (x0 + x1) / 2, y = (y0 + y1) / 2 }
			end
		end
	end
	for id, d in pairs(ns.Dungeons) do
		local name = ns.DungeonMap.Name(id)
		local at = Plain(name):find(want, 1, true)
		if at then out[#out + 1] = { file = d.name, name = name, kind = d.raid and "raid" or "dungeon", first = at == 1, dungeon = id } end
	end
	table.sort(out, function(a, b)
		if a.first ~= b.first then return a.first end
		if a.name ~= b.name then return a.name < b.name end
		return a.file < b.file
	end)
	while #out > MOST do out[#out] = nil end
	return out
end

--------------------------------------------------------------------------------
local Window = ns.Window

local rings = CreateFrame("Frame", nil, Window.canvas)
rings:SetAllPoints(Window.canvas)
rings:SetFrameLevel(ns.Layers.top)
local ring = rings:CreateTexture(nil, "OVERLAY")
ring:SetTexture("Interface\\Cooldown\\ping4")
ring:SetBlendMode("ADD")
ring:Hide()
Search.ring = ring
local at, age

local function Point(x, y)
	at, age = { x, y }, 0
end

Window.OnTick(function(dt)
	if not at then return end
	age = age + dt
	if age >= PULSE then
		at = nil
		ring:Hide()
		return
	end
	local part = age % (PULSE / 3) / (PULSE / 3)
	local x, y = Window.view:ToScreen(at[1], at[2])
	ring:ClearAllPoints()
	ring:SetPoint("CENTER", rings, "TOPLEFT", x, -y)
	ring:SetWidth(PULSE_SIZE * (0.3 + 0.7 * part))
	ring:SetHeight(PULSE_SIZE * (0.3 + 0.7 * part))
	ring:SetAlpha(1 - part)
	ring:Show()
end)

local box = CreateFrame("EditBox", "OpenMapSearch", Window.strip, "InputBoxTemplate")
box:SetWidth(170)
box:SetHeight(20)
box:SetPoint("RIGHT", Window.strip, "RIGHT", -8, 0)
box:SetAutoFocus(false)
ns.Look.Field(box)
local hint = box:CreateFontString(nil, "OVERLAY", "GameFontDisable")
hint:SetPoint("LEFT", box, "LEFT", 2, 0)
hint:SetText(L["Search a zone..."])
Search.box, Search.hint = box, hint
ns.Go.button:SetPoint("RIGHT", box, "LEFT", -12, 0)

local list = CreateFrame("Frame", nil, Window.frame)
list:SetPoint("TOPRIGHT", box, "BOTTOMRIGHT", 0, -2)
list:SetWidth(230)
list:SetFrameLevel(ns.Layers.top + 20)
list:EnableMouse(true)
ns.Look.Backdrop(list, { bgFile = "Interface\\DialogFrame\\UI-DialogBox-Background",
	edgeFile = "Interface\\Tooltips\\UI-Tooltip-Border", edgeSize = 12, insets = { left = 3, right = 3, top = 3, bottom = 3 } },
	{ 1, 1, 1, 1 }, { 1, 1, 1, 1 }, { 0.06, 0.06, 0.07, 0.97 })
list:Hide()
local rows, results = {}, {}
Search.list, Search.rows = list, rows

function Search.Go(result)
	if result.dungeon then
		ns.DungeonMap.Open(result.dungeon)
	else
		Window.ShowZone(result.file)
		Point(result.x, result.y)
	end
	box:SetText("")
	box:ClearFocus()
	list:Hide()
end

for i = 1, MOST do
	local row = CreateFrame("Button", nil, list)
	row:SetWidth(218)
	row:SetHeight(18)
	row:SetPoint("TOPLEFT", list, "TOPLEFT", 6, -6 - (i - 1) * 18)
	ns.Look.Hover(row)
	row.text = row:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
	row.text:SetPoint("LEFT", row, "LEFT", 4, 0)
	row:SetScript("OnClick", function() Search.Go(results[i]) end)
	rows[i] = row
end

local function Update()
	local text = box:GetText()
	if text == "" and not box:HasFocus() then hint:Show() else hint:Hide() end
	results = Search.Find(text)
	for i, row in ipairs(rows) do
		local r = results[i]
		if r then
			row.text:SetText(KINDS[r.kind] and r.name .. " |cff999999" .. KINDS[r.kind] .. "|r" or r.name)
			row:Show()
		else
			row:Hide()
		end
	end
	if #results > 0 then
		list:SetHeight(12 + #results * 18)
		list:Show()
	else
		list:Hide()
	end
end
box:SetScript("OnTextChanged", Update)
box:SetScript("OnEditFocusGained", function()
	Window.CloseDrop()
	Update()
end)
box:SetScript("OnEditFocusLost", Update)
box:SetScript("OnEnterPressed", function() if results[1] then Search.Go(results[1]) end end)
box:SetScript("OnEscapePressed", function()
	box:SetText("")
	box:ClearFocus()
end)
Window.OnClosed(function()
	at = nil
	ring:Hide()
	box:SetText("")
	box:ClearFocus()
end)

-- to the player, close up; keep: at the zoom it's at. False if they aren't on this map
function Search.FindMe(keep)
	local x, y = ns.Position.Player(true)
	if not x then return false end
	Window.GlideTo(x, y, keep and Window.view.target or math.max(Window.view.target, 12))
	Point(x, y)
	return true
end
