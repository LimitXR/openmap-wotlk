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
local held, spare = {}, {}                   -- mark -> the pin that has it; and those that have none
Points.sets, Points.pins = sets, pins

-- a set: { key = its setting (always = it has none), from = times the whole map it shows from, size = px, marks = { { x =, y =, look = } },
-- Tip = fn(pin), Click = fn(pin), stack = true or how near, small = sized as Questie's,
-- scale = the setting for its size, if it isn't iconSize }. A pin's marks: those drawn as one.
-- low: under all there are yet. Marks = fn(view): those in view, in place of marks, already put together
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

-- a big set's marks by where they are, in squares of CELL units, so only those about the view are gone through; always in
-- the same order, or which of a crowd is drawn would change as the map is moved
local CELL, BIG = 20, 60
local found, NONE = {}, {}
local function Around(set, l, t, r, b)
	local marks = set.marks
	if #marks < BIG or set.moves then return marks end
	if set.sorted ~= #marks then
		set.sorted, set.cells = #marks, {}
		for _, mark in ipairs(marks) do
			local key = math.floor(mark.x / CELL) * 1000 + math.floor(mark.y / CELL)
			local cell = set.cells[key] or {}
			set.cells[key] = cell
			cell[#cell + 1] = mark
		end
	end
	local n = 0
	for c = math.floor(l / CELL), math.floor(r / CELL) do
		for row = math.max(0, math.floor(t / CELL)), math.floor(b / CELL) do
			for _, mark in ipairs(set.cells[c * 1000 + row] or NONE) do
				n = n + 1
				found[n] = mark
			end
		end
	end
	for i = #found, n + 1, -1 do found[i] = nil end
	return found
end

-- what's to be drawn: { set, x, y, size, alpha, marks = those drawn as one }, the same tables each time
local spots, drawing = {}, 0
local function Spots(view)
	local n, times, scale = 0, view:Times(), ns.Get("iconSize")
	for _, set in ipairs(sets) do
		local alpha = (set.always or ns.Get(set.key)) and math.min(1, (times - set.from) / FADE) or 0
		if alpha > 0 then
			local size, first = set.size * (set.scale and ns.Get(set.scale) or scale) * (set.small and ns.Questie.Grown(times) or 1), n + 1
			local near = set.stack and (size * (set.stack == true and STACKED or set.stack)) ^ 2
			local l, t = view:ToWorld(-size, -size)
			local r, b = view:ToWorld(view.w + size, view.h + size)
			for _, mark in ipairs(set.Marks and set.Marks(view) or Around(set, l, t, r, b)) do
				if set.low and n >= MOST then break end      -- (the places always have room)
				-- (most of thousands are far from here: told by where they are, before anything's worked out)
				local here, x, y = mark.door or mark.x > l and mark.x < r and mark.y > t and mark.y < b, nil, nil
				if here then x, y = view:ToScreen(Where(mark, view)) end
				if here and x > -size and y > -size and x < view.w + size and y < view.h + size then
					local under
					if near then
						for i = first, n do
							local spot = spots[i]
							if (spot.x - x) ^ 2 + (spot.y - y) ^ 2 < near then under = spot.marks break end
						end
					end
					if under then
						under[#under + 1] = mark
					else
						n = n + 1
						local spot = spots[n] or { marks = {} }
						spots[n] = spot
						spot.set, spot.x, spot.y, spot.size, spot.alpha = set, x, y, size, alpha
						for i = #spot.marks, 2, -1 do spot.marks[i] = nil end
						spot.marks[1], mark.drawing = mark, drawing
					end
				end
			end
		end
	end
	return n
end

-- a mark keeps its pin for as long as it's in view: moving the map only moves them
local function Draw()
	drawing = drawing + 1
	local n, level = Spots(Window.view), layer:GetFrameLevel()      -- (it's raised with the window)
	for mark, pin in pairs(held) do
		if mark.drawing ~= drawing then
			held[mark] = nil
			spare[#spare + 1] = pin
			Leave(pin)
			pin.lit:Hide()
			pin:Hide()
		end
	end
	for i = 1, n do
		local spot = spots[i]
		local mark, set = spot.marks[1], spot.set
		local pin = held[mark]
		if not pin then
			pin = table.remove(spare) or Pin(#pins + 1)
			held[mark] = pin
			pin:Show()
		end
		Paint(pin, mark.look)                    -- (a stronghold's changes with who holds it)
		pin.set, pin.px, pin.py, pin.marks = set, spot.x, spot.y, spot.marks
		pin:SetPoint("CENTER", layer, "TOPLEFT", spot.x, -spot.y)
		if pin.size ~= spot.size then
			pin.size = spot.size
			Look.Size(pin, spot.size)
		end
		if pin.faint ~= spot.alpha then
			pin.faint = spot.alpha
			pin:SetAlpha(spot.alpha)
		end
		local at = set.low and level or level + 1
		if pin:GetFrameLevel() ~= at then pin:SetFrameLevel(at) end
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
Points.BOAT, Points.ZEPPELIN, Points.GOES = BOAT, ZEPPELIN, GOES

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
local ways = { key = "dungeons", always = true, from = ZONE, size = 26, stack = true, moves = true, marks = {} }      -- (to their doors and back)
-- (a wing with more than one door is once in the list)
local function Ways(pin)
	local list, seen = {}, {}
	for _, mark in ipairs(pin.marks) do
		local key = mark.id * 100 + (mark.wing or 0)
		if not seen[key] then
			seen[key] = true
			list[#list + 1] = mark
		end
	end
	return list
end
function ways.Tip(pin)
	local list, lines = Ways(pin), {}
	local id = list[1].id
	if #list == 1 then
		lines = ns.DungeonMap.Parts(id, list[1].wing)
		if list[1].back then lines[#lines + 1] = { L["Back way in"], 0.8, 0.8, 0.8 } end
	else
		for i, mark in ipairs(list) do lines[i] = ns.DungeonMap.WayName(mark.id, mark.wing) end
	end
	lines[#lines + 1] = { Look.Keys(#list > 1 and L["Click: pick one and open its map"] or L["Click: open its map"]), 0.6, 0.6, 0.6 }
	Look.Tip(pin, "ANCHOR_RIGHT", #list > 1 and L["Dungeons and raids"] or ns.DungeonMap.Name(id), unpack(lines))
end
function ways.Click(pin)
	local list, items = Ways(pin), {}
	if #list == 1 then return ns.DungeonMap.Open(list[1].id, list[1].floor) end
	for i, mark in ipairs(list) do
		items[i] = { ns.DungeonMap.WayName(mark.id, mark.wing), nil, function() ns.DungeonMap.Open(mark.id, mark.floor) end }
	end
	Points.Choose(pin, items)
end
for _, at in ipairs(ns.Entrances) do
	ways.marks[#ways.marks + 1] = { x = at[1], y = at[2], id = at[3], door = at[4] and { at[4], at[5] }, wing = at.wing, floor = at.floor, back = at.back, look = ns.Dungeons[at[3]].raid and RAID or DUNGEON }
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
