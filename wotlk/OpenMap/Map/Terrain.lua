-- The terrain, zoomed in: the client's own minimap images over the painted map, more of them the closer it is
-- (upstream's Map/Close.lua). They're where Data/Minimap.lua says; the images are the game's own files. The
-- painted sea, and mountains nobody can reach, go over them (Layers.lua's shore).

local _, ns = ...

local Terrain = {}
ns.Terrain = Terrain

local IMAGES = "Textures\\Minimap\\"
-- where it begins, is mixed in, and has taken over, in times the whole map's view: after the 10th turn of the wheel,
-- by the 11th (nearly whole: half mixed, the shore over it wouldn't match) and the 12th. Upstream's is at 20, 34 and
-- 48; there the images are blown up well past their own size
local FROM, HALF, DEEP = 9, 11, 14
local MIX, MOST = 0.8, 0.85
local GREY = 0.35                            -- how much of its colour is taken out, so it sits with the paper

-- how much of it shows, that many times closer than the whole map
function Terrain.Mix(times)
	if not ns.Get("terrain") then return 0 end
	if times <= HALF then return MIX * math.max(0, times - FROM) / (HALF - FROM) end
	return MIX + (MOST - MIX) * math.min(1, (times - HALF) / (DEEP - HALF))
end

-- on a faint map (Fade.lua) a square with no image would let more through than those round it: plain, in the terrain's own
-- dark green, under the shore that covers it
local WHITE, FLAT = "Interface\\Buttons\\WHITE8X8", "3a3a2a"

local function Tint(tex, look)
	if tex.look == look then return end
	tex.look = look
	tex:SetVertexColor(tonumber(look:sub(1, 2), 16) / 255, tonumber(look:sub(3, 4), 16) / 255, tonumber(look:sub(5, 6), 16) / 255)
end

-- sheets: Layers.lua's, for the grids underneath and those above, and each's in grey (this client can't take only
-- some of a picture's colour out: a grey copy lies over it, thinly)
function Terrain.Draw(view, under, underGrey, over, overGrey)
	local alpha = Terrain.Mix(view:Times())
	if alpha <= 0 then return end
	local x0, y0 = view:ToWorld(0, 0)
	local x1, y1 = view:ToWorld(view.w, view.h)
	local thin = GREY * alpha
	local faint = ns.Fade.at < 1
	local plain = (alpha - thin) / (1 - thin)      -- (the two together cover as much as alpha would)
	for n, g in ipairs(ns.Minimap) do
		local sheet, grey = g.above and over or under, g.above and overGrey or underGrey
		for c = math.max(g.cols[1], math.floor((x0 - g.left) / g.size)), math.min(g.cols[2], math.floor((x1 - g.left) / g.size)) do
			for r = math.max(g.rows[1], math.floor((y0 - g.top) / g.size)), math.min(g.rows[2], math.floor((y1 - g.top) / g.size)) do
				local tile = g.tiles[c * 100 + r]
				if faint and not tile and not g.above then
					local l, t = g.left + c * g.size, g.top + r * g.size
					local tex = sheet:Get("flat" .. n * 10000 + c * 100 + r, WHITE, 0)
					if tex then
						Tint(tex, FLAT)
						tex:SetAlpha(alpha)
						sheet:Place(tex, view, l, t, l + g.size, t + g.size)
					end
				end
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
