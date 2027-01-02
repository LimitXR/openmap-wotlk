-- The towers, camps and the like that the two sides fight over out in the world, with the game's own marks for them. Where they
-- are is from the client's tables (Data/Points.lua); who holds them the client only knows for the zone the player is in, so
-- elsewhere they're grey, as nobody's.

local _, ns = ...
local L = ns.L

local Strongholds = {}

local Window, Look = ns.Window, ns.Look
local EVERY = 5                              -- seconds between looks at who holds them, with the map open
local NEAR = 0.8                             -- units: the client's mark this near one of them is its
local FROM = 4.2                             -- times the whole map they show from: a zone fills it
local SIZE = 14                              -- px: they fill theirs, so less than the others'
local ACROSS, CELL, SHEET = 14, 18, 256      -- the sheet's marks in a row, and its px

-- a mark by the client's number for it, as WorldMap_GetPOITextureCoords has it
local looks = {}
local function Mark(i)
	if not looks[i] then
		local x, y = i % ACROSS * CELL + 1, math.floor(i / ACROSS) * CELL + 1
		looks[i] = { texture = "Interface\\Minimap\\POIIcons", coord = { x / SHEET, (x + CELL - 1) / SHEET, y / SHEET, (y + CELL - 1) / SHEET } }
	end
	return looks[i]
end
Strongholds.LOOK = Mark(6)                   -- (a grey tower)

local set = { key = "strongholds", from = FROM, size = SIZE, small = true, marks = {} }
function set.Tip(pin)
	local mark = pin.marks[1]
	Look.Tip(pin, "ANCHOR_RIGHT", mark.now or L[mark.name], mark.state and mark.state ~= "" and mark.state or false)
end
for i, at in ipairs(ns.Holds) do
	set.marks[i] = { x = at[1], y = at[2], name = at[4], empty = Mark(at[3]), look = Mark(at[3]) }
end
ns.Points.Add(set)
Strongholds.marks = set.marks
ns.Strongholds = Strongholds

local function Nearest(x, y)
	local best, least = nil, NEAR * NEAR
	for _, mark in ipairs(set.marks) do
		local d = (mark.x - x) ^ 2 + (mark.y - y) ^ 2
		if d < least then best, least = mark, d end
	end
	return best
end

local zone                                   -- the one they were last read in
local function Read()
	local home = ns.Position.Home()
	local x0, y0, x1, y1 = ns.Geometry.Rect(home)
	if zone ~= home then
		for _, mark in ipairs(set.marks) do mark.look, mark.now, mark.state = mark.empty, nil, nil end
		zone = home
		Window.Redraw()
	end
	if not x0 or IsInInstance() then return end
	local any
	for _, mark in ipairs(set.marks) do any = any or mark.x > x0 and mark.x < x1 and mark.y > y0 and mark.y < y1 end
	if not any then return end
	ns.Position.On(home, function()
		for i = 1, GetNumMapLandmarks() do
			local name, state, icon, x, y = GetMapLandmarkInfo(i)
			local mark = icon and icon > 0 and Nearest(ns.Geometry.FromZone(home, x, y))
			if mark and (mark.look ~= Mark(icon) or mark.state ~= state) then
				mark.look, mark.now, mark.state = Mark(icon), name, state
				Window.Redraw()
			end
		end
	end)
end

local since = 0
local function Again()
	since = 0
	if ns.Get("strongholds") then Read() end
end
Window.OnOpened(Again)
ns.OnSetting("strongholds", function() if Window.IsOpen() then Again() end end)
Window.OnTick(function(dt)
	since = since + dt
	if since >= EVERY and Window.view:Times() >= FROM then Again() end
end)
