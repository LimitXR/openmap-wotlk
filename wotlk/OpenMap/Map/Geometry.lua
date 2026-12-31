-- Where things are on the stitched map (1002 x 668 units; Data/Zones.lua), and whose land a spot is.

local _, ns = ...

local Geometry = {}
ns.Geometry = Geometry

Geometry.WIDTH, Geometry.HEIGHT = 1002, 668

-- the worlds there are on the plane: Azeroth, and Outland well to the right of it. The map shows one at a time
Geometry.WORLDS = { azeroth = { 0, 0, Geometry.WIDTH, Geometry.HEIGHT }, outland = ns.Outland.rect }
function Geometry.WorldAt(x) return x > Geometry.WIDTH + 50 and "outland" or "azeroth" end

-- a zone's, city's or continent's map: its left, top, right and bottom
function Geometry.Rect(name)
	local z = name and ns.Zones[name]
	if z then return z[2], z[3], z[4], z[5] end
	z = name and ns.Continents[name]
	if z then return z[1], z[2], z[3], z[4] end
end

-- a spot on a map (0..1 from its top left, as the game gives them) -> the stitched map; nil if it isn't on it
function Geometry.FromZone(name, mx, my)
	local x0, y0, x1, y1 = Geometry.Rect(name)
	if not x0 then return nil end
	return x0 + (x1 - x0) * mx, y0 + (y1 - y0) * my
end

function Geometry.ToZone(name, x, y)
	local x0, y0, x1, y1 = Geometry.Rect(name)
	if not x0 then return nil end
	return (x - x0) / (x1 - x0), (y - y0) / (y1 - y0)
end

local names                  -- zone id -> name
local rows = { azeroth = {}, outland = {} }      -- the owners' rows, taken apart as they're asked for

-- the zone or city a spot is in, or nil (the sea, the void)
function Geometry.ZoneAt(x, y)
	if not names then
		names = {}
		for name, z in pairs(ns.Zones) do names[z[1]] = name end
	end
	local world = Geometry.WorldAt(x)
	local owner, at = world == "outland" and ns.Outland.owner or ns.Owner, Geometry.WORLDS[world]
	local rows, step = rows[world], owner.step
	local col, r = math.floor((x - at[1]) / step), math.floor((y - at[2]) / step) + 1
	local packed = owner.rows[r]
	if not packed or col < 0 then return nil end
	local row = rows[r]
	if not row then
		row = {}
		local last = 0
		for n, id in packed:gmatch("(%d+):(%d+)") do
			last = last + tonumber(n)
			row[#row + 1] = { last, tonumber(id) }
		end
		rows[r] = row
	end
	for _, run in ipairs(row) do
		if col < run[1] then return names[run[2]] end
	end
end

-- a map's name as the player knows it
function Geometry.Name(name) return ns.names and ns.names[name] or name end
