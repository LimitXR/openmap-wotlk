-- The herbs, veins and the rest that GatherMate has saved, its own or imported: read from it as they're drawn, never kept
-- or changed here. Which are shown is picked in OpenMap's menu, apart from GatherMate's filters. It works with GatherMate
-- and GatherMate2, which number their zones and places differently.
-- There are thousands: a zone's are only read once it's in view, those by one another are put together once for each
-- step of the zoom, not at each drawing, and only so many in a frame.

local _, ns = ...
local L = ns.L

local Gather = {}
ns.Gather = Gather

local Window, Look = ns.Window, ns.Look
local FROM = 4.2                             -- times the whole map they show from: a zone fills it
local STEP = math.log(1.25)                  -- a turn of the wheel: what they're put together anew for
local NEAR, FAR = 1, 2                       -- how near two of a kind are one icon, by its size: close up, and from FROM
local CLOSE = 12                             -- times the whole map NEAR is for
local SHORE = 1.2                            -- units: how far off Outland's edge, as it's drawn, one still is on it
local MANY = 800                             -- places put together in one frame; the rest wait for the next
local LINES = 10                             -- of a tooltip

-- GatherMate's kinds of place, in the menu's order; another it has goes after them under its own name
local KNOWN = {
	{ type = "Mining", key = "gather_mines", name = L["Minerals"], look = Look.Icon("Trade_Mining") },
	{ type = "Herb Gathering", key = "gather_herbs", name = L["Herbs"], look = Look.Icon("Trade_Herbalism") },
	{ type = "Fishing", key = "gather_fish", name = L["Fishing pools"], look = Look.Icon("Trade_Fishing") },
	{ type = "Extract Gas", key = "gather_gas", name = L["Gas clouds"], look = Look.Icon("INV_Gizmo_ZapThrottleGasCollector") },
	{ type = "Treasure", key = "gather_treasure", name = L["Treasures"], look = Look.Icon("INV_Box_02") },
}
local byType = {}
local hidden = {}                            -- [node's number] = true: not shown, kept for the account

--------------------------------------------------------------------------------
-- GatherMate's
--------------------------------------------------------------------------------
local function Usable(gm)
	return type(gm) == "table" and type(gm.gmdbs) == "table" and type(gm.nodeIDs) == "table" and type(gm.reverseNodeIDs) == "table"
		and type(gm.nodeTextures) == "table"
end

-- each: its number for one of the zones here (nil if it has none), and a saved place's x, y and floor
local READERS = {
	{ name = "GatherMate2", Is = function(gm) return type(gm.mapData) == "table" and gm.mapData.MapAreaId and gm.mapData.DecodeLoc end,
		Zone = function(gm, file) return gm.mapData:MapAreaId(file) end,
		Place = function(gm, at) return gm.mapData:DecodeLoc(at) end },
	{ name = "GatherMate", Is = function(gm) return type(gm.zoneData) == "table" and gm.getXY end,
		-- (by its name in the client's language; one it doesn't know is numbered 0)
		Zone = function(gm, file)
			local row = ns.names and ns.names[file] and gm.zoneData[ns.names[file]]
			return row and row[3] ~= 0 and row[3] or nil
		end,
		Place = function(gm, at) return gm:getXY(at) end },
}

-- the one to read: with both, the one that has something saved
local gm, reader
local function Source()
	if gm then return gm end
	local empty
	for _, r in ipairs(READERS) do
		local found = _G[r.name]
		if Usable(found) and r.Is(found) then
			for _, db in pairs(found.gmdbs) do
				if next(db) then
					gm, reader = found, r
					return gm
				end
			end
			empty = empty or { found, r }
		end
	end
	if empty then reader = empty[2] return empty[1] end
end

function Gather.IsHere() return Source() ~= nil end

-- the kinds there are, for the menu
function Gather.Types()
	local from, list = Source(), {}
	if not from then return list end
	for name in pairs(from.gmdbs) do
		if not byType[name] then
			local t = { other = true, type = name, key = "gather_" .. name:lower():gsub("%W", "_"), name = name, look = Look.Icon("INV_Misc_Bag_10") }
			byType[name], KNOWN[#KNOWN + 1] = t, t
			ns.NewSetting(t.key, false)
			ns.OnSetting(t.key, Window.Redraw)
		end
	end
	for _, t in ipairs(KNOWN) do if not t.other or from.gmdbs[t.type] then list[#list + 1] = t end end
	return list
end

function Gather.Name(kind, id)
	local names = Source().reverseNodeIDs[kind]
	return names and names[id] or "?"
end

local looks = {}
function Gather.Look(kind, id)
	if not looks[id] then
		local files = Source().nodeTextures[kind]
		looks[id] = { texture = files and files[id] or "Interface\\Icons\\INV_Misc_QuestionMark" }
	end
	return looks[id]
end

-- whether it has anything saved
function Gather.Any()
	for _, t in ipairs(Gather.Types()) do if #Gather.Saved(t.type) > 0 then return true end end
	return false
end

-- the numbers of those of a kind that are saved anywhere, in GatherMate's order, which is about that of the skill they ask for
local saved = {}
function Gather.Saved(kind)
	if not saved[kind] then
		local seen, list = {}, {}
		for _, places in pairs(Source().gmdbs[kind] or {}) do
			for _, id in pairs(places) do
				if not seen[id] then
					seen[id] = true
					list[#list + 1] = id
				end
			end
		end
		table.sort(list)
		saved[kind] = list
	end
	return saved[kind]
end

--------------------------------------------------------------------------------
-- which are shown
--------------------------------------------------------------------------------
local places, groups = {}, {}                -- [zone][kind] = those read; [step][zone][kind] = as they're put together at it
local step, last                             -- the zoom's now, and the one before

local function Changed()
	groups, last = {}, nil
	Window.Redraw()
end

function Gather.Shows(id) return not hidden[id] end

-- (with its kind off none of them is ticked: the first one ticked is the only one, and without the last one it's off again)
function Gather.Show(t, id, on)
	local all, left = Gather.Saved(t.type), false
	if on and not ns.Get(t.key) then for _, other in ipairs(all) do hidden[other] = true end end
	hidden[id] = not on and true or nil
	for _, other in ipairs(all) do left = left or not hidden[other] end
	if not left then for _, other in ipairs(all) do hidden[other] = nil end end
	ns.Set(t.key, left)
	Changed()
end

-- only that one of its kind; asked again, all of them
function Gather.Only(t, id)
	local alone = ns.Get(t.key) and not hidden[id]
	for _, other in ipairs(Gather.Saved(t.type)) do
		if other ~= id and not hidden[other] then alone = false end
	end
	for _, other in ipairs(Gather.Saved(t.type)) do hidden[other] = not alone and other ~= id or nil end
	ns.Set(t.key, true)
	Changed()
end

--------------------------------------------------------------------------------
-- what's in view
--------------------------------------------------------------------------------
-- a zone's of a kind: { x, y, number, ... }, three to a place
-- a zone's saved places of a kind, how many there are and their sum: whether they've changed
local function Count(all)
	local n, sum = 0, 0
	for at, id in pairs(all or {}) do n, sum = n + 1, sum + at + id end
	return n, sum
end

-- (some data has places out in Outland's void, where there's nothing; in Azeroth it's the sea, which has its own)
local function Lost(x, y)
	if ns.Geometry.WorldAt(x) ~= "outland" or ns.Geometry.ZoneAt(x, y) then return false end
	for c = -1, 1 do
		for r = -1, 1 do if ns.Geometry.ZoneAt(x + c * SHORE, y + r * SHORE) then return false end end
	end
	return true
end

local function Read(file, kind)
	places[file] = places[file] or {}
	local list = places[file][kind]
	if list then return list end
	local zone = reader.Zone(gm, file)
	local all = zone and gm.gmdbs[kind][zone]
	list = { kind = kind, zone = zone }
	list.count, list.sum = Count(all)
	if all then
		local order, n = {}, 0
		for at in pairs(all) do
			n = n + 1
			order[n] = at
		end
		table.sort(order)                    -- (the same ones are always put together)
		n = 0
		for _, at in ipairs(order) do
			local mx, my, floor = reader.Place(gm, at)
			local x, y = ns.Geometry.FromZone(file, mx, my, floor)
			if x and not Lost(x, y) then
				list[n + 1], list[n + 2], list[n + 3] = x, y, all[at]
				n = n + 3
			end
		end
	end
	-- (a zone whose name isn't known yet is asked for again)
	if zone or reader.name ~= "GatherMate" or ns.names and ns.names[file] then places[file][kind] = list end
	return list
end

-- a zone's, with those nearer than that one mark: { x, y, look, kind, counts = { [number] = how many }, n }
local function Group(list, kind, near)
	local marks, cells = {}, {}
	local near2 = near * near
	for i = 1, #list, 3 do
		local x, y, id = list[i], list[i + 1], list[i + 2]
		if not hidden[id] then
			local cx, cy, into = math.floor(x / near), math.floor(y / near), nil
			for c = cx - 1, cx + 1 do
				for r = cy - 1, cy + 1 do
					local cell = cells[c * 65536 + r]
					if cell and not into then
						for _, mark in ipairs(cell) do
							if (mark.x - x) ^ 2 + (mark.y - y) ^ 2 < near2 then into = mark break end
						end
					end
				end
			end
			if not into then
				into = { x = x, y = y, kind = kind, counts = {}, n = 0 }
				marks[#marks + 1] = into
				local key = cx * 65536 + cy
				cells[key] = cells[key] or {}
				table.insert(cells[key], into)
			end
			into.counts[id], into.n = (into.counts[id] or 0) + 1, into.n + 1
		end
	end
	-- (drawn as what there's most of)
	for _, mark in ipairs(marks) do
		local best
		for id, n in pairs(mark.counts) do
			if not best or n > mark.counts[best] or n == mark.counts[best] and id < best then best = id end
		end
		mark.look = Gather.Look(kind, best)
	end
	return marks
end

local set
local shown, NONE = {}, {}
local function Marks(view)
	for i = #shown, 1, -1 do shown[i] = nil end
	if not Source() or not gm then return shown end
	-- (where the zoom is going: put together once for it, not for each step on the way)
	local now = math.floor(math.log(math.max(FROM, view:Times(view.target))) / STEP + 0.5)
	if now ~= step then step, last = now, step end
	groups[step] = groups[step] or {}
	local done, before, spent = groups[step], groups[last] or NONE, 0
	local at = math.exp(now * STEP)          -- (this step's zoom, not the one it's at on the way)
	local far = math.max(0, math.min(1, (CLOSE - at) / (CLOSE - FROM)))
	local px = set.size * ns.Get("gatherSize") * ns.Questie.Grown(at)
	local near = px * (NEAR + (FAR - NEAR) * far) / (at * view:Whole())
	local room = px / view.scale
	local x0, y0 = view:ToWorld(0, 0)
	local x1, y1 = view:ToWorld(view.w, view.h)
	x0, y0, x1, y1 = x0 - room, y0 - room, x1 + room, y1 + room
	for file, z in pairs(ns.Zones) do
		if z[2] < x1 and z[4] > x0 and z[3] < y1 and z[5] > y0 then
			for _, t in ipairs(KNOWN) do
				if gm.gmdbs[t.type] and ns.Get(t.key) then
					local of = done[file]
					if not of then
						of = {}
						done[file] = of
					end
					local marks = of[t.type]
					if not marks then
						if spent < MANY then
							local list = Read(file, t.type)
							marks, spent = Group(list, t.type, near), spent + #list / 3
							of[t.type] = marks
						else
							-- (as they were till then)
							marks = before[file] and before[file][t.type] or NONE
							Window.Redraw()
						end
					end
					for _, mark in ipairs(marks) do
						if mark.x > x0 and mark.x < x1 and mark.y > y0 and mark.y < y1 then shown[#shown + 1] = mark end
					end
				end
			end
		end
	end
	return shown
end

local function Tip(pin)
	local mark, ids, lines = pin.marks[1], {}, {}
	for id in pairs(mark.counts) do ids[#ids + 1] = id end
	table.sort(ids, function(a, b)
		if mark.counts[a] ~= mark.counts[b] then return mark.counts[a] > mark.counts[b] end
		return a < b
	end)
	for i, id in ipairs(ids) do
		local n = mark.counts[id]
		lines[i] = Gather.Name(mark.kind, id) .. (n > 1 and " |cffb0b0b0x" .. n .. "|r" or "")
	end
	if #lines == 1 then return Look.Tip(pin, "ANCHOR_RIGHT", lines[1]) end
	Look.Tip(pin, "ANCHOR_RIGHT", byType[mark.kind].name, unpack(lines, 1, LINES))
end

set = ns.Points.Add({ key = "gather", always = true, from = FROM, size = ns.Questie.SIZE * 0.8, small = true, scale = "gatherSize", Marks = Marks, Tip = Tip }, true)

--------------------------------------------------------------------------------
-- read anew when it may have changed
--------------------------------------------------------------------------------
-- only the zones where something has are read again
local function Stale()
	local was = gm
	gm, saved = nil, {}
	if not Source() or gm ~= was then
		places = {}
		Changed()
	end
	for _, kinds in pairs(places) do
		for kind, list in pairs(kinds) do
			local n, sum = Count(list.zone and gm.gmdbs[kind] and gm.gmdbs[kind][list.zone])
			if n ~= list.count or sum ~= list.sum then
				kinds[kind] = nil
				Changed()
			end
		end
	end
	ns.Panel.Refresh()
end
Gather.Stale = Stale
-- (one zoom's are enough to open with again)
Window.OnClosed(function() groups = { [step or 0] = groups[step or 0] } end)

-- (what others send each other goes in without a word: so every time the map's opened too)
Window.OnOpened(Stale)

for _, t in ipairs(KNOWN) do
	byType[t.type] = t
	ns.NewSetting(t.key, false)
	ns.OnSetting(t.key, Window.Redraw)
end
ns.OnSetting("gatherSize", Changed)
Window.OnChanged(Changed)

ns.OnLoaded(function()
	hidden = ns.Kept("gatherHidden")
	-- GatherMate's own messages, by the library it sends them with
	local events = type(LibStub) == "table" and LibStub("AceEvent-3.0", true)
	if not events then return end
	for _, name in ipairs({ "GatherMate", "GatherMate2" }) do
		for _, what in ipairs({ "NodeAdded", "NodeDeleted", "Cleanup", "DataImport", "ConfigChanged" }) do
			events.RegisterMessage(Gather, name .. what, function() if Window.IsOpen() then Stale() end end)
		end
	end
end)
