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

-- a grid's tiles over a part of the map: its columns and rows there
local function Over(g, x0, y0, x1, y1)
	return math.max(g.cols[1], math.floor((x0 - g.left) / g.size)), math.min(g.cols[2], math.floor((x1 - g.left) / g.size)),
		math.max(g.rows[1], math.floor((y0 - g.top) / g.size)), math.min(g.rows[2], math.floor((y1 - g.top) / g.size))
end

-- a tile's picture and its grey copy (a file's name is only put together to load it)
local function Pair(sheet, grey, key, tile)
	local tex = sheet.all[key]
	if tex == nil then tex = sheet:Get(key, IMAGES .. tile:sub(7) .. ".blp", 2) end
	local copy = tex and grey.all[key]
	if tex and copy == nil then copy = grey:Get(key, IMAGES .. tile:sub(7) .. ".blp", 1) end
	return tex, copy
end

-- loads what's in a part of the map, for when it's in view; gen: this drawing's, so they aren't given up for others
function Terrain.Load(x0, y0, x1, y1, under, underGrey, over, overGrey, gen)
	for n, g in ipairs(ns.Minimap) do
		local c0, c1, r0, r1 = Over(g, x0, y0, x1, y1)
		for c = c0, c1 do
			for r = r0, r1 do
				local tile = g.tiles[c * 100 + r]
				if tile then
					local tex, copy = Pair(g.above and over or under, g.above and overGrey or underGrey, n * 10000 + c * 100 + r, tile)
					if tex then tex.gen = gen end
					if copy then copy.gen = gen end
				end
			end
		end
	end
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
		local c0, c1, r0, r1 = Over(g, x0, y0, x1, y1)
		for c = c0, c1 do
			for r = r0, r1 do
				local tile = g.tiles[c * 100 + r]
				if faint and not tile and not g.above then
					local l, t = g.left + c * g.size, g.top + r * g.size
					local tex = sheet:Get("flat" .. n * 10000 + c * 100 + r, WHITE, 0)
					if tex then
						Tint(tex, FLAT)
						sheet:Alpha(tex, alpha)
						sheet:Place(tex, view, l, t, l + g.size, t + g.size)
					end
				end
				if tile then
					local l, t = g.left + c * g.size, g.top + r * g.size
					local tex, copy = Pair(sheet, grey, n * 10000 + c * 100 + r, tile)
					if tex then
						if not tex.look then Tint(tex, tile:sub(1, 6)) end
						sheet:Alpha(tex, copy and plain or alpha)
						sheet:Place(tex, view, l, t, l + g.size, t + g.size)
					end
					if copy then
						if not copy.grey_ then
							copy.grey_ = true
							copy:SetDesaturated(1)
						end
						if not copy.look then Tint(copy, tile:sub(1, 6)) end
						grey:Alpha(copy, thin)
						grey:Place(copy, view, l, t, l + g.size, t + g.size)
					end
				end
			end
		end
	end
end
