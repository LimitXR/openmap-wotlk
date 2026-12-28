-- The terrain, zoomed in: the client's own minimap images over the painted map, more of them the closer it is
-- (upstream's Map/Close.lua). They're where Data/Minimap.lua says; the images are the game's own files.

local _, ns = ...

local Terrain = {}
ns.Terrain = Terrain

local IMAGES = "Textures\\Minimap\\"
local FROM, HALF, DEEP = 20, 34, 48          -- the scales where it begins, is mixed in, and has taken over
local MIX, MOST = 0.45, 0.85
local TINT = { 1, 0.93, 0.80 }               -- toward the parchment

-- how much of it shows at a scale
function Terrain.Mix(scale)
	if not ns.Get("terrain") then return 0 end
	if scale <= HALF then return MIX * math.max(0, scale - FROM) / (HALF - FROM) end
	return MIX + (MOST - MIX) * math.min(1, (scale - HALF) / (DEEP - HALF))
end

-- sheets: Layers.lua's for the grids underneath and those above
function Terrain.Draw(view, under, over)
	local alpha = Terrain.Mix(view.scale)
	if alpha <= 0 then return end
	local x0, y0 = view:ToWorld(0, 0)
	local x1, y1 = view:ToWorld(view.w, view.h)
	local ocean = ns.Minimap.ocean
	for n, g in ipairs(ns.Minimap) do
		local sheet = g.above and over or under
		for c = math.max(g.cols[1], math.floor((x0 - g.left) / g.size)), math.min(g.cols[2], math.floor((x1 - g.left) / g.size)) do
			for r = math.max(g.rows[1], math.floor((y0 - g.top) / g.size)), math.min(g.rows[2], math.floor((y1 - g.top) / g.size)) do
				local cell = c * 100 + r
				if not g.none[cell] then
					local name, tex = g.tiles[cell], nil
					local key = n * 10000 + cell
					if name then
						tex = sheet:Get(key, IMAGES .. name .. ".blp", 2)
						if tex then tex:SetVertexColor(TINT[1], TINT[2], TINT[3]) end
					else
						tex = sheet:Fill(key, ocean[1] * TINT[1], ocean[2] * TINT[2], ocean[3] * TINT[3])
					end
					if tex then
						tex:SetAlpha(alpha)
						sheet:Place(tex, view, g.left + c * g.size, g.top + r * g.size, g.left + (c + 1) * g.size, g.top + (r + 1) * g.size)
					end
				end
			end
		end
	end
end
