-- The terrain, zoomed in: the client's own minimap images over the painted map, more of them the closer it is
-- (upstream's Map/Close.lua). They're where Data/Minimap.lua says; the images are the game's own files. The
-- painted sea, and mountains nobody can reach, go over them (Layers.lua's shore).

local _, ns = ...

local Terrain = {}
ns.Terrain = Terrain

local IMAGES = "Textures\\Minimap\\"
local FROM, HALF, DEEP = 20, 34, 48          -- the scales where it begins, is mixed in, and has taken over
local MIX, MOST = 0.45, 0.85
local GREY = 0.35                            -- how much of its colour is taken out, so it sits with the paper

-- how much of it shows at a scale
function Terrain.Mix(scale)
	if not ns.Get("terrain") then return 0 end
	if scale <= HALF then return MIX * math.max(0, scale - FROM) / (HALF - FROM) end
	return MIX + (MOST - MIX) * math.min(1, (scale - HALF) / (DEEP - HALF))
end

local function Tint(tex, look)
	if tex.look == look then return end
	tex.look = look
	tex:SetVertexColor(tonumber(look:sub(1, 2), 16) / 255, tonumber(look:sub(3, 4), 16) / 255, tonumber(look:sub(5, 6), 16) / 255)
end

-- sheets: Layers.lua's, for the grids underneath and those above, and each's in grey (this client can't take only
-- some of a picture's colour out: a grey copy lies over it, thinly)
function Terrain.Draw(view, under, underGrey, over, overGrey)
	local alpha = Terrain.Mix(view.scale)
	if alpha <= 0 then return end
	local x0, y0 = view:ToWorld(0, 0)
	local x1, y1 = view:ToWorld(view.w, view.h)
	local thin = GREY * alpha
	local plain = (alpha - thin) / (1 - thin)      -- (the two together cover as much as alpha would)
	for n, g in ipairs(ns.Minimap) do
		local sheet, grey = g.above and over or under, g.above and overGrey or underGrey
		for c = math.max(g.cols[1], math.floor((x0 - g.left) / g.size)), math.min(g.cols[2], math.floor((x1 - g.left) / g.size)) do
			for r = math.max(g.rows[1], math.floor((y0 - g.top) / g.size)), math.min(g.rows[2], math.floor((y1 - g.top) / g.size)) do
				local tile = g.tiles[c * 100 + r]
				if tile then
					local key, file, look = n * 10000 + c * 100 + r, IMAGES .. tile:sub(7) .. ".blp", tile:sub(1, 6)
					local l, t = g.left + c * g.size, g.top + r * g.size
					local tex = sheet:Get(key, file, 2)
					local copy = tex and grey:Get(key, file, 1)
					if tex then
						Tint(tex, look)
						tex:SetAlpha(copy and plain or alpha)
						sheet:Place(tex, view, l, t, l + g.size, t + g.size)
					end
					if copy then
						if not copy.grey_ then
							copy.grey_ = true
							copy:SetDesaturated(1)
						end
						Tint(copy, look)
						copy:SetAlpha(thin)
						grey:Place(copy, view, l, t, l + g.size, t + g.size)
					end
				end
			end
		end
	end
end
