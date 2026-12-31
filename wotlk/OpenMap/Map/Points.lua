-- The game's places as icons (upstream's Map/Pins.lua, its docks in Map/Stitch.lua, Flights.lua and the ways in of
-- Dungeons.lua): quays, zeppelin towers, flight masters, dungeons and raids. Each kind is a set, shown from its own
-- zoom while its option is on; Townsfolk.lua adds more.

local _, ns = ...
local L = ns.L

local Points = {}
ns.Points = Points

local Window, Look = ns.Window, ns.Look
local FADE = 0.3                             -- times the whole map a set takes to come in
local MOST = 500                             -- of the low sets' icons at once
local STACKED = 0.95                         -- icons of a stacking set nearer than this much of one are drawn as one
local ZONE = 4.2                            -- times it the places show from: a zone fills the map (as for Questie's icons)
local GOES = 6                               -- times the whole map the other end of a crossing is shown at

local layer = CreateFrame("Frame", nil, Window.canvas)
layer:SetAllPoints(Window.canvas)
layer:SetFrameLevel(ns.Layers.top + 1)       -- (under the quests)
Points.layer = layer

local sets, pins = {}, {}
Points.sets, Points.pins = sets, pins

-- a set: { key = its setting, from = times the whole map it shows from, size = px, marks = { { x =, y =, look = } },
-- Tip = fn(pin), Click = fn(pin), stack =, levels = fn(marks) -> text under it }. A pin's marks: those drawn as one.
-- low: under all there are yet
function Points.Add(set, low)
	set.marks, set.low = set.marks or {}, low
	table.insert(sets, low and 1 or #sets + 1, set)
	ns.OnSetting(set.key, Window.Redraw)
	return set
end

local function Leave(pin)
	if not pin.entered then return end
	pin.entered = nil
	Look.NoTip()
end

local function Pin(i)
	local pin = CreateFrame("Button", nil, layer)
	pin.icon = pin:CreateTexture(nil, "ARTWORK")
	pin.icon:SetAllPoints(pin)
	pin.lit = pin:CreateTexture(nil, "OVERLAY")
	pin.lit:SetAllPoints(pin)
	pin.lit:SetBlendMode("ADD")
	pin.lit:Hide()
	pin.marks = {}
	pin:RegisterForClicks("LeftButtonUp", "RightButtonUp")
	pin:SetScript("OnEnter", function()
		pin.entered = true
		pin.lit:Show()
		pin.set.Tip(pin)
	end)
	pin:SetScript("OnLeave", function()
		pin.lit:Hide()
		Leave(pin)
	end)
	pin:SetScript("OnClick", function(_, button)
		if Window.WasDragged() then return end
		if button == "RightButton" then return Window.Out() end
		if pin.set.Click then
			Leave(pin)
			pin.set.Click(pin)
		end
	end)
	-- (the map can be dragged by them too)
	pin:SetScript("OnMouseDown", function(_, button) Window.Press(button) end)
	pin:SetScript("OnMouseUp", function() Window.Release() end)
	pins[i] = pin
	return pin
end

local function Paint(pin, look)
	if pin.look == look then return end
	pin.look = look
	for _, tex in ipairs({ pin.icon, pin.lit }) do
		tex:SetTexture(look.texture)
		if look.coord then tex:SetTexCoord(unpack(look.coord)) else tex:SetTexCoord(0, 1, 0, 1) end
	end
end

-- a spreading set's overlapping icons slid apart, and those at one point fanned out: how far each goes from its place.
-- (After DragonUI's map pins, Copyright (c) 2026 NeticSoul, MIT licence.) It hangs on the zoom alone, so moving the map
-- doesn't shift them
local APART, PASSES = 0.9, 8
local function Spread(set, scale, size)
	if set.spreadAt == scale and set.spreadSize == size then return end
	set.spreadAt, set.spreadSize = scale, size
	local marks, least = set.marks, size * APART
	for _, mark in ipairs(marks) do mark.px, mark.py = mark.x * scale, mark.y * scale end
	for _ = 1, PASSES do
		local moved
		for i = 1, #marks - 1 do
			local a = marks[i]
			for j = i + 1, #marks do
				local b = marks[j]
				local dx, dy = b.px - a.px, b.py - a.py
				if dx < least and dx > -least and dy < least and dy > -least then
					local dist = math.sqrt(dx * dx + dy * dy)
					if dist < least - 0.01 then
						if dist < 0.5 then
							local angle = (i + j) * 2.399
							dx, dy, dist = math.cos(angle), math.sin(angle), 1
						end
						local push = (least - dist) / dist * 0.5
						a.px, a.py = a.px - dx * push, a.py - dy * push
						b.px, b.py = b.px + dx * push, b.py + dy * push
						moved = true
					end
				end
			end
		end
		if not moved then break end
	end
	for _, mark in ipairs(marks) do mark.dx, mark.dy = mark.px - mark.x * scale, mark.py - mark.y * scale end
end

local function Draw()
	local n, view = 0, Window.view
	local times = view.scale / view:MinScale()
	local level, scale = layer:GetFrameLevel(), ns.Get("iconSize")      -- (it's raised with the window)
	for _, set in ipairs(sets) do
		local alpha = ns.Get(set.key) and math.min(1, (times - set.from) / FADE) or 0
		if alpha > 0 then
			local size, first = set.size * scale, n + 1
			if set.spread then Spread(set, view.scale, size) end
			for _, mark in ipairs(set.marks) do
				if set.low and n >= MOST then break end      -- (the places always have room)
				local x, y = view:ToScreen(mark.x, mark.y)
				if set.spread then x, y = x + mark.dx, y + mark.dy end
				if x > -size and y > -size and x < view.w + size and y < view.h + size then
					local under
					if set.stack then
						for i = first, n do
							if (pins[i].px - x) ^ 2 + (pins[i].py - y) ^ 2 < (size * STACKED) ^ 2 then under = pins[i] break end
						end
					end
					if under then
						under.marks[#under.marks + 1] = mark
					else
						n = n + 1
						local pin = pins[n] or Pin(n)
						if pin.entered and pin.marks[1] ~= mark then
							pin.lit:Hide()
							Leave(pin)
						end
						pin.set, pin.px, pin.py, pin.marks = set, x, y, { mark }
						Paint(pin, mark.look)
						Look.Size(pin, size)
						pin:ClearAllPoints()
						pin:SetPoint("CENTER", layer, "TOPLEFT", x, -y)
						pin:SetFrameLevel(set.low and level or level + 1)
						pin:SetAlpha(alpha)
						pin:Show()
					end
				end
			end
		end
	end
	for i = n + 1, #pins do
		if pins[i].entered then Leave(pins[i]) end
		pins[i].lit:Hide()
		pins[i]:Hide()
	end
end
Window.OnDraw(Draw)
ns.OnSetting("iconSize", Window.Redraw)

--------------------------------------------------------------------------------
-- where one icon stands for several: a list to pick from
--------------------------------------------------------------------------------
local chooser = CreateFrame("Frame", nil, Window.area)
chooser:SetFrameLevel(ns.Layers.top + 20)
chooser:EnableMouse(true)
chooser:SetBackdrop({ bgFile = "Interface\\DialogFrame\\UI-DialogBox-Background",
	edgeFile = "Interface\\Tooltips\\UI-Tooltip-Border", edgeSize = 12, insets = { left = 3, right = 3, top = 3, bottom = 3 } })
chooser:Hide()
chooser.rows = {}
Points.chooser = chooser

local function Row(i)
	local row = CreateFrame("Button", nil, chooser)
	row:SetHeight(20)
	row:SetPoint("TOPLEFT", chooser, "TOPLEFT", 6, -6 - (i - 1) * 20)
	row:SetHighlightTexture("Interface\\QuestFrame\\UI-QuestTitleHighlight", "ADD")
	row.text = Look.Text(row, "GameFontNormal")
	row.text:SetPoint("LEFT", row, "LEFT", 5, 0)
	row.more = Look.Text(row, "GameFontHighlightSmall")
	row.more:SetPoint("RIGHT", row, "RIGHT", -5, 0)
	row:SetScript("OnClick", function()
		chooser:Hide()
		row.go()
	end)
	chooser.rows[i] = row
	return row
end

-- items: { text, what's at its right, fn() }
function Points.Choose(pin, items)
	local wide = 0
	for i, item in ipairs(items) do
		local row = chooser.rows[i] or Row(i)
		row.text:SetText(item[1])
		row.more:SetText(item[2] or "")
		row.go = item[3]
		wide = math.max(wide, row.text:GetStringWidth() + row.more:GetStringWidth() + 34)
		row:Show()
	end
	for i, row in ipairs(chooser.rows) do
		row:SetWidth(wide)
		if i > #items then row:Hide() end
	end
	local w, h = wide + 12, #items * 20 + 12
	Look.Size(chooser, w, h)
	chooser:ClearAllPoints()
	-- (kept on the map)
	chooser:SetPoint("TOPLEFT", Window.area, "TOPLEFT", math.max(4, math.min(Window.view.w - w - 4, pin.px + 8)),
		-math.max(4, math.min(Window.view.h - h - 4, pin.py + 8)))
	chooser:Show()
	Points.view = { Window.view.x, Window.view.y, Window.view.scale }
end
-- (it goes with the map it was opened on)
Window.OnDraw(function()
	local at, view = Points.view, Window.view
	if at and (at[1] ~= view.x or at[2] ~= view.y or at[3] ~= view.scale) then
		Points.view = nil
		chooser:Hide()
	end
end)
Window.area:HookScript("OnMouseDown", function() chooser:Hide() end)
Window.OnClosed(function() chooser:Hide() end)

--------------------------------------------------------------------------------
-- boats and zeppelins: click for the other end
--------------------------------------------------------------------------------
-- the anchors of Blizzard's own map: 18 px cells of the places' sheet
local function Anchor(col) return { texture = "Interface\\Minimap\\POIIcons", coord = { (18 * col + 1) / 256, (18 * col + 18) / 256, 181 / 256, 198 / 256 } } end
local BOATS = { Alliance = Anchor(6), Horde = Anchor(8) }
local NEUTRAL, ZEPPELIN = Anchor(5), { texture = "Interface\\Minimap\\Vehicle-Air-Horde" }
Points.BOAT, Points.ZEPPELIN = BOATS.Alliance, ZEPPELIN

-- a dock's port and zone: "Ratchet, The Barrens"
local function Port(dock)
	local zone = ns.Geometry.ZoneAt(dock[3], dock[4])
	local city = L[dock[5]] == L[dock[6]]
	return city and L[dock[5]] or L[dock[5]] .. ", " .. (zone and ns.names and ns.names[zone] or L[dock[6]])
end

local function Sail(mark)
	local to = ns.Docks[mark.dock[7]]
	Window.GlideTo(to[3], to[4], Window.view:MinScale() * GOES)
end

local function DockTip(pin)
	local lines = {}
	for _, mark in ipairs(pin.marks) do
		local whose = mark.dock[2]
		lines[#lines + 1] = L["To %s"]:format(Port(ns.Docks[mark.dock[7]]))
		if whose and whose ~= UnitFactionGroup("player") then lines[#lines] = { lines[#lines] .. " (" .. L[whose] .. ")", 1, 0.5, 0.4 } end
	end
	lines[#lines + 1] = { Look.Keys(#pin.marks > 1 and L["Click: pick one and go to its other end"] or L["Click: go to the other end"]), 0.6, 0.6, 0.6 }
	Look.Tip(pin, "ANCHOR_RIGHT", (pin.marks[1].dock[1] == "zeppelin" and L["Zeppelin"] or L["Boat"]) .. " - " .. L[pin.marks[1].dock[5]], unpack(lines))
end

local function DockClick(pin)
	if #pin.marks == 1 then return Sail(pin.marks[1]) end
	local items = {}
	for i, mark in ipairs(pin.marks) do items[i] = { Port(ns.Docks[mark.dock[7]]), nil, function() Sail(mark) end } end
	Points.Choose(pin, items)
end

local boats = { key = "boats", from = ZONE, size = 26, stack = true, Tip = DockTip, Click = DockClick, marks = {} }
local zeppelins = { key = "zeppelins", from = ZONE, size = 30, stack = true, Tip = DockTip, Click = DockClick, marks = {} }
for _, dock in ipairs(ns.Docks) do
	local zeppelin = dock[1] == "zeppelin"
	local set = zeppelin and zeppelins or boats
	set.marks[#set.marks + 1] = { x = dock[3], y = dock[4], dock = dock, look = zeppelin and ZEPPELIN or BOATS[dock[2] or 0] or NEUTRAL }
end

--------------------------------------------------------------------------------
-- flight masters: your faction's
--------------------------------------------------------------------------------
-- (upstream's: green, as the game's own flight map shows one you can fly to)
local FLIGHT = { texture = "Interface\\TaxiFrame\\UI-Taxi-Icon-Green" }
Points.FLIGHT = FLIGHT
local flights = { key = "flightMasters", from = ZONE, size = 22, stack = true, marks = {} }
function flights.Tip(pin)
	local names = {}
	for i, mark in ipairs(pin.marks) do names[i] = mark.name end
	Look.Tip(pin, "ANCHOR_RIGHT", L["Flight master"], unpack(names))
end
Window.OnOpened(function()
	local mine = UnitFactionGroup("player")
	if #flights.marks > 0 or not mine then return end
	for _, f in ipairs(ns.Flights) do
		if not f[2] or f[2] == mine then
			local place = f[1]:match("^(.-), ") or f[1]
			flights.marks[#flights.marks + 1] = { x = f[3], y = f[4], look = FLIGHT, name = L[place] }
		end
	end
end)

--------------------------------------------------------------------------------
-- dungeons and raids: click for its map
--------------------------------------------------------------------------------
-- this client has no such marks for a map: the group finder's, or Blizzard's later ones as DragonUI shows them on its
-- map (read from its own file, so both maps mark them alike)
local DUNGEON = { texture = "Interface\\LFGFrame\\LFGIcon-Dungeon" }
local RAID = { texture = "Interface\\LFGFrame\\LFGIcon-Raid" }
if IsAddOnLoaded("DragonUI") then
	local sheet = "Interface\\AddOns\\DragonUI\\Textures\\WorldMap\\mappins"
	DUNGEON = { texture = sheet, coord = { 0, 50 / 256, 0, 50 / 128 } }
	RAID = { texture = sheet, coord = { 64 / 256, 114 / 256, 0, 50 / 128 } }
end
Points.DUNGEON, Points.RAID = DUNGEON, RAID

local ways = { key = "dungeons", from = ZONE, size = 28, spread = true, marks = {} }
function ways.Tip(pin)
	local id = pin.marks[1].id
	local lines = ns.DungeonMap.Parts(id)
	lines[#lines + 1] = { Look.Keys(L["Click: open its map"]), 0.6, 0.6, 0.6 }
	Look.Tip(pin, "ANCHOR_RIGHT", ns.DungeonMap.Name(id), unpack(lines))
end
function ways.Click(pin) ns.DungeonMap.Open(pin.marks[1].id) end
for _, at in ipairs(ns.Entrances) do
	for _, id in ipairs(at[3]) do
		ways.marks[#ways.marks + 1] = { x = at[1], y = at[2], id = id, look = ns.Dungeons[id].raid and RAID or DUNGEON }
	end
end

-- (their pictures are loaded with the addon, not as the map moves)
for _, look in ipairs({ BOATS.Alliance, ZEPPELIN, FLIGHT, DUNGEON, RAID }) do
	local tex = layer:CreateTexture()
	tex:SetTexture(look.texture)
	tex:Hide()
end

Points.Add(flights)
Points.Add(boats)
Points.Add(zeppelins)
Points.Add(ways)
