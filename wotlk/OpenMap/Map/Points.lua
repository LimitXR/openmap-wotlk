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
local STACKED = 0.95                         -- icons of a stacking set nearer than this much of one are drawn as one (or its own `stack`)
local ZONE = 4.2                            -- times it the places show from: a zone fills the map (as for Questie's icons)
local GOES = 6                               -- times the whole map the other end of a crossing is shown at

local layer = CreateFrame("Frame", nil, Window.canvas)
layer:SetAllPoints(Window.canvas)
layer:SetFrameLevel(ns.Layers.top + 1)       -- (under the quests)
Points.layer = layer

local sets, pins = {}, {}
Points.sets, Points.pins = sets, pins

-- a set: { key = its setting (always = it has none), from = times the whole map it shows from, size = px, marks = { { x =, y =, look = } },
-- Tip = fn(pin), Click = fn(pin), stack = true or how near, small = sized as Questie's }. A pin's marks: those drawn as one.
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
		if look.coord then tex:SetTexCoord(unpack(look.coord))
		elseif look.square then tex:SetTexCoord(0.06, 0.94, 0.06, 0.94) else tex:SetTexCoord(0, 1, 0, 1) end
	end
end

-- where a mark is: what's deep in a cave is marked at the way down to it, and goes to its own place as the cave comes up
local function Where(mark, view)
	if not mark.door then return mark.x, mark.y end
	local part = ns.Under.Deep(view, mark.door[1], mark.door[2])
	return mark.x + (mark.door[1] - mark.x) * part, mark.y + (mark.door[2] - mark.y) * part
end

local function Draw()
	local n, view = 0, Window.view
	local times = view:Times()
	local level, scale = layer:GetFrameLevel(), ns.Get("iconSize")      -- (it's raised with the window)
	for _, set in ipairs(sets) do
		local alpha = (set.always or ns.Get(set.key)) and math.min(1, (times - set.from) / FADE) or 0
		if alpha > 0 then
			local size, first = set.size * scale * (set.small and ns.Questie.Grown(times) or 1), n + 1
			local near = set.stack and (size * (set.stack == true and STACKED or set.stack)) ^ 2
			for _, mark in ipairs(set.marks) do
				if set.low and n >= MOST then break end      -- (the places always have room)
				local x, y = view:ToScreen(Where(mark, view))
				if x > -size and y > -size and x < view.w + size and y < view.h + size then
					local under
					if set.stack then
						for i = first, n do
							if (pins[i].px - x) ^ 2 + (pins[i].py - y) ^ 2 < near then under = pins[i] break end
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
local chooser = Look.Menu(Window.area)
chooser:SetFrameLevel(ns.Layers.top + 20)
Points.chooser = chooser

-- items: Look.Menu's
function Points.Choose(pin, items)
	local w, h = chooser:Fill(items)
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
-- upstream's: Blizzard's cargo ship and the Horde's airship. This client hasn't got the ship: it's in Media
local BOAT = { texture = "Interface\\AddOns\\OpenMap\\Media\\Marks\\Boat", coord = { 0.0078125, 0.7421875, 0.0078125, 0.7421875 } }
local ZEPPELIN = { texture = "Interface\\Minimap\\Vehicle-Air-Horde" }
Points.BOAT, Points.ZEPPELIN = BOAT, ZEPPELIN

-- a dock's port and zone: "Ratchet, The Barrens"
local function Port(dock)
	local zone = ns.Geometry.ZoneAt(dock[3], dock[4])
	local city = L[dock[5]] == L[dock[6]]
	return city and L[dock[5]] or L[dock[5]] .. ", " .. (zone and ns.names and ns.names[zone] or L[dock[6]])
end

local function Sail(mark)
	local to = ns.Docks[mark.dock[7]]
	Window.GlideTo(to[3], to[4], Window.view:Whole() * GOES)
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

local boats = { key = "boats", from = ZONE, size = 30, stack = true, Tip = DockTip, Click = DockClick, marks = {} }
local zeppelins = { key = "zeppelins", from = ZONE, size = 30, stack = true, Tip = DockTip, Click = DockClick, marks = {} }
for _, dock in ipairs(ns.Docks) do
	local zeppelin = dock[1] == "zeppelin"
	local set = zeppelin and zeppelins or boats
	set.marks[#set.marks + 1] = { x = dock[3], y = dock[4], dock = dock, look = zeppelin and ZEPPELIN or BOAT }
end

--------------------------------------------------------------------------------
-- flight masters: your faction's
--------------------------------------------------------------------------------
local FLIGHT = { texture = "Interface\\Minimap\\Tracking\\FlightMaster" }
Points.FLIGHT = FLIGHT
local flights = { key = "flightMasters", from = ZONE, size = ns.Questie.SIZE, small = true, stack = true, marks = {} }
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
-- Blizzard's later whirls, as DragonUI's map has them: this client has no such marks. (50 px across in the middle of 64)
local WHIRL = { 7 / 64, 57 / 64, 7 / 64, 57 / 64 }
local DUNGEON = { texture = "Interface\\AddOns\\OpenMap\\Media\\Marks\\Dungeon", coord = WHIRL }
local RAID = { texture = "Interface\\AddOns\\OpenMap\\Media\\Marks\\Raid", coord = WHIRL }
Points.DUNGEON, Points.RAID = DUNGEON, RAID

-- (those by one another are one icon until the map's close enough for each to have its own)
local ways = { key = "dungeons", always = true, from = ZONE, size = 26, stack = true, marks = {} }
function ways.Tip(pin)
	local id, lines = pin.marks[1].id, {}
	if #pin.marks == 1 then
		lines = ns.DungeonMap.Parts(id)
	else
		for i, mark in ipairs(pin.marks) do lines[i] = ns.DungeonMap.Name(mark.id) end
	end
	lines[#lines + 1] = { Look.Keys(#pin.marks > 1 and L["Click: pick one and open its map"] or L["Click: open its map"]), 0.6, 0.6, 0.6 }
	Look.Tip(pin, "ANCHOR_RIGHT", #pin.marks > 1 and L["Dungeons and raids"] or ns.DungeonMap.Name(id), unpack(lines))
end
function ways.Click(pin)
	if #pin.marks == 1 then return ns.DungeonMap.Open(pin.marks[1].id) end
	local items = {}
	for i, mark in ipairs(pin.marks) do items[i] = { ns.DungeonMap.Name(mark.id), nil, function() ns.DungeonMap.Open(mark.id) end } end
	Points.Choose(pin, items)
end
for _, at in ipairs(ns.Entrances) do
	ways.marks[#ways.marks + 1] = { x = at[1], y = at[2], id = at[3], door = at[4] and { at[4], at[5] }, look = ns.Dungeons[at[3]].raid and RAID or DUNGEON }
end

-- (their pictures are loaded with the addon, not as the map moves)
for _, look in ipairs({ BOAT, ZEPPELIN, FLIGHT, DUNGEON, RAID }) do
	local tex = layer:CreateTexture()
	tex:SetTexture(look.texture)
	tex:Hide()
end

Points.Add(flights)
Points.Add(boats)
Points.Add(zeppelins)
Points.Add(ways)
