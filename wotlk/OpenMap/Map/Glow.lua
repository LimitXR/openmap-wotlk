-- The zone a click would go into, lit under the cursor as on the game's own map (upstream's hoverHighlight,
-- Map/WorldMap.lua). The pictures are the client's: each lies over its zone's whole map. The cities have none.

local _, ns = ...

local Glow = {}
ns.Glow = Glow

local Window = ns.Window
local DEEP = 668 / 1002                      -- of the picture, which is square: a map's shape

local layer = CreateFrame("Frame", nil, Window.canvas)
layer:SetAllPoints(Window.canvas)
layer:SetFrameLevel(ns.Layers.top)
local light = layer:CreateTexture(nil, "ARTWORK")
light:SetBlendMode("ADD")
light:Hide()
Glow.light = light

local lit                                    -- the zone whose picture it has
local x, y, scale, w, h                      -- the view it was last put in place for
Window.OnTick(function()
	local zone = ns.Get("hoverHighlight") and Window.canvas:IsShown() and Window.IsPointed() and Window.Aim()
	local z = zone and ns.Zones[zone]
	if not z or z.city then return light:Hide() end
	local view = Window.view
	if zone == lit and x == view.x and y == view.y and scale == view.scale and w == view.w and h == view.h then return light:Show() end
	x, y, scale, w, h = view.x, view.y, view.scale, view.w, view.h
	if zone ~= lit then
		lit = zone
		light:SetTexture("Interface\\WorldMap\\" .. zone .. "\\" .. zone .. "Highlight")
		light:SetTexCoord(0, 1, 0, DEEP)
	end
	local x0, y0 = view:ToScreen(z[2], z[3])
	light:SetPoint("TOPLEFT", layer, "TOPLEFT", x0, -y0)
	ns.Look.Size(light, (z[4] - z[2]) * view.scale, (z[5] - z[3]) * view.scale)
	light:Show()
end)
Window.OnClosed(function() light:Hide() end)
