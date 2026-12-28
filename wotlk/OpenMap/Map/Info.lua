-- The line at the bottom: the zone under the cursor, its levels and the place on its own map; the player's
-- when the cursor is elsewhere.

local _, ns = ...

local Info = {}
ns.Info = Info

local text = ns.Window.foot:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
text:SetPoint("RIGHT", ns.Window.foot, "RIGHT", -18, 0)
Info.text = text

function Info.Line(x, y)
	local zone = x and ns.Geometry.ZoneAt(x, y)
	if not zone then return "" end
	local line, levels = ns.Geometry.Name(zone), ns.Levels[zone]
	if levels and ns.Get("showLevels") then line = line .. (" (%d-%d)"):format(levels[1], levels[2]) end
	if ns.Get("showCoords") then
		local mx, my = ns.Geometry.ToZone(zone, x, y)
		line = line .. ("  %.1f %.1f"):format(mx * 100, my * 100)
	end
	return line
end

local shown
ns.Window.OnTick(function()
	local x, y = ns.Window.CursorOnMap()
	if not x then x, y = ns.Units.PlayerPlace() end
	local line = Info.Line(x, y)
	if line ~= shown then
		shown = line
		text:SetText(line)
	end
end)
