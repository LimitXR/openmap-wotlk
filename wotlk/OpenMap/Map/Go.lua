-- Picking a continent and a zone from a list, as with the two at the top of the game's own map: one button before the
-- search. It opens on the zones of the continent in view, the other continents first.

local _, ns = ...
local L = ns.L

local Go = {}
ns.Go = Go

local Window = ns.Window
local BACK = "|cff999999<|r  "

-- the continents in the client's order (GetMapContinents), and which a zone is in
local function Continent(file)
	local x0, _, x1 = ns.Geometry.Rect(file)
	if ns.Geometry.WorldAt(x0) == "outland" then return 3 end
	if ns.Zones[file] and ns.Zones[file].north then return 4 end
	return (x0 + x1) / 2 < ns.Geometry.WIDTH / 2 and 1 or 2
end

-- a continent's zones and cities, { file, name }, by name
function Go.Zones(continent)
	local out = {}
	for _, list in ipairs({ ns.Zones, ns.Lands }) do
		for file in pairs(list) do
			if Continent(file) == continent then out[#out + 1] = { file, ns.Geometry.Name(file) } end
		end
	end
	table.sort(out, function(a, b) return a[2] < b[2] end)
	return out
end

local function Most() return math.max(5, math.floor((Window.view.h - 24) / 20)) end

local Continents
local function Zones(continent)
	local items = { again = true, { BACK .. (select(continent, GetMapContinents())), nil, function() Continents() end, stay = true } }
	for _, zone in ipairs(Go.Zones(continent)) do
		local file = zone[1]
		items[#items + 1] = { zone[2], ns.Get("showLevels") and ns.Info.Levels(file) or nil, function() Window.ShowZone(file) end }
	end
	Window.Drop(Go.button, items, Most())
end

function Continents()
	local items = { again = true }
	for i, name in ipairs({ GetMapContinents() }) do items[i] = { name, ">", function() Zones(i) end, stay = true } end
	Window.Drop(Go.button, items)
end

Go.button = Window.Button(Window.strip, L["Zones"], function()
	if Window.drop and Window.drop:IsShown() and Window.drop.of == Go.button then return Window.CloseDrop() end
	local view = Window.view
	local zone = not ns.Cosmic.IsOpen() and not ns.DungeonMap.Shown() and view:Times() >= 1.5 and ns.Geometry.ZoneAt(view.x, view.y)
	if zone then Zones(Continent(zone)) else Continents() end
end)
