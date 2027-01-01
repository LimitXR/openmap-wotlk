-- What the map says of itself (upstream's Map/Extras.lua): the zone under the cursor with its levels, large at the
-- top; the player's place and the cursor's in the bottom right corner; and over the map, the path to what's in
-- view, Cosmic > world > continent > zone, each a button.

local _, ns = ...
local L = ns.L

local Info = {}
ns.Info = Info

local Window, Look = ns.Window, ns.Look
local EVERY = 0.05
local NUMBERS = 74                           -- px: the numbers' own box, wide enough for "100.0, 100.0"

local over = CreateFrame("Frame", nil, Window.area)
over:SetAllPoints(Window.area)
over:SetFrameLevel(ns.Layers.top + 8)
Info.over = over
local title = over:CreateFontString(nil, "OVERLAY")
title:SetFont(Look.FONT, 26, "OUTLINE")
title:SetTextColor(1, 0.93, 0.76)            -- (the colour of the game's own map's)
title:SetShadowColor(0, 0, 0, 1)
title:SetShadowOffset(1, -1)
title:SetPoint("TOP", over, "TOP", 0, -14)
Info.title = title

-- a zone's levels in the colour a quest of them would have for the player: above them red or orange, below
-- them green or grey; "" without any
function Info.Levels(zone)
	local levels = ns.Levels[zone]
	if not levels then return "" end
	local lo, hi, level = levels[1], levels[2], UnitLevel("player") or 1
	local c = level < lo and GetQuestDifficultyColor(lo) or level > hi and GetQuestDifficultyColor(hi - 2) or { r = 1, g = 0.5, b = 0.25 }
	return (" |cff%02x%02x%02x(%s)|r"):format(c.r * 255, c.g * 255, c.b * 255, lo == hi and hi or lo .. "-" .. hi)
end

local function Coord(x, y)
	if not x or x < 0 or x > 1 or y < 0 or y > 1 then return "|cff808080--|r" end
	return ("%.1f, %.1f"):format(x * 100, y * 100)
end

-- a label: black with a thin bronze edge, a name in gold and its numbers in a box of their own (moving the mouse
-- changes the numbers, never its size)
local bar = CreateFrame("Frame", nil, over)
bar:SetAllPoints(over)
Info.bar = bar
local function Pill(label)
	local pill = CreateFrame("Frame", nil, bar)
	pill:SetHeight(22)
	Look.Backdrop(pill, Look.BOX, { 0, 0, 0, 0.78 }, { 0.55, 0.42, 0.25, 0.8 }, { 0.06, 0.06, 0.07, 0.85 })
	local fs = Look.Text(pill, "GameFontNormalSmall")
	Look.Dress(function(dark) fs:SetTextColor(unpack(dark and Look.ACCENT or { 1, 0.82, 0 })) end)
	fs:SetPoint("LEFT", pill, "LEFT", 9, 0)
	fs.at = Look.Text(pill, "GameFontHighlightSmall")
	fs.at:SetJustifyH("RIGHT")
	fs.at:SetWidth(NUMBERS)
	fs.at:SetPoint("RIGHT", pill, "RIGHT", -9, 0)
	function fs:Label(text)
		if text == self.said then return end
		self.said = text
		self:SetText(text)
		pill:SetWidth(math.floor(self:GetStringWidth() + NUMBERS + 28))
	end
	function fs:At(text)
		if text == self.at.said then return end
		self.at.said = text
		self.at:SetText(text)
	end
	fs:Label(label)
	fs.pill = pill
	return fs
end
Info.player, Info.cursor = Pill(PLAYER), Pill("")
Info.player.pill:SetPoint("BOTTOMRIGHT", bar, "BOTTOMRIGHT", -8, 8)
Info.cursor.pill:SetPoint("RIGHT", Info.player.pill, "LEFT", -6, 0)

--------------------------------------------------------------------------------
-- the path
--------------------------------------------------------------------------------
local CONTINENTS = { "Kalimdor", "Azeroth" }
local function Continent(x, y)
	-- (Northrend first: Kalimdor's square reaches under it, and its own past its coasts)
	if y < 230 and x > 358 and x < 642 then return "Northrend", (select(4, GetMapContinents())) end
	for i, name in ipairs(CONTINENTS) do
		local x0, y0, x1, y1 = ns.Geometry.Rect(name)
		if x0 and x >= x0 and x <= x1 and y >= y0 and y <= y1 then return name, (select(i, GetMapContinents())) end
	end
end

local crumbs = {}
Info.crumbs = crumbs
local function Crumb(i)
	local c = CreateFrame("Button", nil, Window.strip)
	c:SetHeight(20)
	c.text = Look.Text(c, "GameFontNormal")
	c.text:SetPoint("LEFT", c, "LEFT", 4, 0)
	Look.Hover(c)
	c:SetScript("OnClick", function() if c.go then c.go() end end)
	if i == 1 then
		-- (past the window's round picture, which the dark style hasn't)
		Look.Dress(function(dark)
			c:ClearAllPoints()
			c:SetPoint("LEFT", Window.strip, "LEFT", dark and 4 or 48, 0)
		end)
	else
		local arrow = c:CreateTexture(nil, "ARTWORK")
		arrow:SetTexture("Interface\\ChatFrame\\ChatFrameExpandArrow")
		Look.Size(arrow, 14)
		arrow:SetPoint("RIGHT", c, "LEFT", -2, 0)
		c:SetPoint("LEFT", crumbs[i - 1], "RIGHT", 18, 0)
	end
	c:Hide()
	return c
end
for i = 1, 4 do crumbs[i] = Crumb(i) end

-- after a dungeon's floor, the button with the list of them
local TICK = "|TInterface\\Buttons\\UI-CheckBox-Check:16|t"
local change = Window.Button(Window.strip, L["Change floor"], function(self)
	local _, at, names = ns.DungeonMap.Floor()
	if not at then return end
	local items = {}
	for i, name in ipairs(names) do items[i] = { name, i == at and TICK or nil, function() ns.DungeonMap.Show(i) end } end
	Window.Drop(self, items)
end)
change:SetPoint("LEFT", crumbs[4], "RIGHT", 6, 0)
change:Hide()
Info.change = change

local shown = {}
local function Say(i, name, go)
	local c = crumbs[i]
	c.go, name = go, name or nil
	if shown[i] == name then return end
	shown[i] = name
	Look.Show(c, name)
	if name then
		c.text:SetText(name)
		c:SetWidth(c.text:GetStringWidth() + 8)
	end
end

-- the cosmic map and a world of it, or none; short: where there's little room, only dots for the first
local WORLDS = { azeroth = L["Azeroth"], outland = L["Outland"] }
local short = false
local function Worlds(world)
	Say(1, short and "..." or L["Cosmic"], ns.Cosmic.Open)
	Say(2, world and WORLDS[world], world and function() Window.ShowWorld(world) end)
end

local function Fill()
	local dungeon = ns.DungeonMap.Shown()
	local name = ns.DungeonMap.Floor()
	Look.Show(change, name)
	if dungeon then
		Worlds(ns.DungeonMap.World(dungeon))
		Say(3, ns.DungeonMap.Name(dungeon))
		return Say(4, name)
	end
	local view, world = Window.view, Window.World()
	if ns.Cosmic.IsOpen() then world = nil end
	Worlds(world)
	local times = view:Times()
	local file, name, zone
	if world == "azeroth" and times >= 1.5 then file, name = Continent(view.x, view.y) end
	if world and times >= 4.5 then zone = ns.Geometry.ZoneAt(view.x, view.y) end
	local called = zone and ns.Geometry.Name(zone)
	local function Go() Window.ShowZone(zone) end
	-- (Outland's a world and a continent)
	if world == "outland" then
		Say(3, called, zone and Go)
		return Say(4)
	end
	Say(3, name, file and function() Window.ShowContinent(view.x, view.y) end)
	Say(4, name and called, zone and Go)
end

local ROOM = 190                             -- px the search keeps at the end of it, and the zones' button (Go.lua) its own
local function Path()
	Fill()
	local wide, last = Look.IsDark() and 4 or 48, 0
	for i = 1, 4 do
		if shown[i] then wide, last = wide + crumbs[i]:GetWidth() + (i > 1 and 18 or 0), i end
	end
	for i, c in ipairs(crumbs) do
		c.text:SetTextColor(unpack(not Look.IsDark() and { 1, 0.82, 0 } or i == last and Look.ACCENT or { 0.95, 0.95, 0.95 }))
	end
	if change:IsShown() then wide = wide + change:GetWidth() + 6 end
	-- (with what the dots save, so it doesn't go to and fro)
	if short then wide = wide + 60 end
	if (wide > Window.view.w - ROOM - ns.Go.button:GetWidth()) ~= short then
		short = not short
		Fill()
	end
end

--------------------------------------------------------------------------------
local since = EVERY
Window.OnTick(function(dt)
	since = since + dt
	if since < EVERY then return end
	since = 0
	Path()
	local x, y = Window.CursorOnMap()
	local zone = x and ns.Geometry.ZoneAt(x, y)
	local text = zone and ns.Geometry.Name(zone) .. (ns.Get("showLevels") and Info.Levels(zone) or "") or ""
	if text ~= title.said then
		title.said = text
		title:SetText(text)
	end
	local coords = ns.Get("showCoords")
	Look.Show(bar, coords)
	if not coords then return end
	local px, py = ns.Units.PlayerPlace()
	local home = px and ns.Geometry.ZoneAt(px, py)
	Info.player:At(Coord(ns.Geometry.ToZone(home, px, py)))
	Look.Show(Info.cursor.pill, zone)
	if zone then
		Info.cursor:Label(ns.Geometry.Name(zone))
		Info.cursor:At(Coord(ns.Geometry.ToZone(zone, x, y)))
	end
end)
