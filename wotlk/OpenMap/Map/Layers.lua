-- What the map is drawn from, bottom to top: Blizzard's world map, its continents' maps, the zones' joined pictures
-- (coarse, sea and all; then fine), the terrain, the sea and the mountains that go over that, the dark or the blank
-- paper over what isn't explored, the city maps and
-- their banners, the caves, the names. How far out each comes in is upstream's (Map/Stitch.lua).

local _, ns = ...

local Layers = { made = 0, failed = 0 }
ns.Layers = Layers

local MEDIA = "Interface\\AddOns\\OpenMap\\Media\\"
local EDGE = 1 / 512                         -- the px of a tile's picture past its square
local AHEAD = 6                              -- units past the view the fine pictures are loaded, for when it's moved
local NEAR_FROM = 5                          -- the scale from which the fine pictures are used
-- ... where a city's map comes in, and where its zone's name banner for it goes; and those of the early ones
-- (the banner goes just as the map comes in, not after it as upstream's does: there's never two of them, nor none)
local CITY, CITY_EARLY = { 9, 10.5, 8.5, 9.75 }, { 8, 9.5, 7.5, 8.75 }
local CITY_OUT = { 13.5, 17 }                -- times the whole map's view a city's map gives way to the terrain at: later than the zones'
local SHORE_IN = 0.2                         -- the terrain's share of the map by which its shore is all in
local PLACES_IN = { 0.5, 0.8 }               -- ... and between which the zones' places' names come in, as the painted ones go
local BUDGET = 16                            -- what may be loaded in one frame: a 512 px picture costs 4, 256 px 2
local SHADE = { 13 / 255, 15 / 255, 20 / 255 }
-- in times the whole map's view: where the continents' maps come in over the world's, then the zones' over those,
-- a hint of them first
local LANDS_IN, HINT = { 1.3, 1.7 }, 0.3
local HINT_IN, ZONES_IN = { azeroth = { 1.8, 3 }, outland = { 2.6, 3.1 } }, { azeroth = { 3, 4.5 }, outland = { 2.6, 3.1 } }      -- (all in by the wheel's first step)
local STAIN_IN, STAIN = { 5, 9 }, 0.8     -- the scales the open sea's mottling comes in at, and the most of it
local STAIN_PX = 256                         -- ... and the least it's drawn at: it keeps its size, however close

local left, waiting, gen = 0, false, 0
local place = "azeroth"                      -- the world on show, and what's put before its pictures' names
local ELSE = { outland = 1e6, north = 2e6, northShore = 2e6 }      -- ... and added to its tiles' numbers, which start again in each
local PREFIX = { azeroth = MEDIA, outland = MEDIA .. "Outland\\" }
-- where a zone's or city's pictures are, of its row in the tables
local function Of(rect, i) return rect.north and MEDIA .. "Northrend\\" or PREFIX[ns.Geometry.WorldAt(rect[i])] end

--------------------------------------------------------------------------------
-- a sheet: one layer's textures, made as they're needed; those not used by a drawing are hidden
--------------------------------------------------------------------------------
local Sheet = {}
Sheet.__index = Sheet
local sheets = {}

-- limit: from this many textures on, hidden ones get the new pictures, so memory doesn't grow without end
local function NewSheet(parent, level, limit)
	local frame = CreateFrame("Frame", nil, parent)
	frame:SetAllPoints(parent)
	frame:SetFrameLevel(parent:GetFrameLevel() + level)
	local sheet = setmetatable({ frame = frame, all = {}, shown = {}, count = 0, limit = limit or 1e9 }, Sheet)
	sheets[#sheets + 1] = sheet
	return sheet
end

function Sheet:New()
	if self.count >= self.limit then
		-- (the one that's gone unused the longest: what's just out of view is the likeliest to be back)
		local old, when = nil, gen
		for key, tex in pairs(self.all) do
			if tex and tex.gen < when and not self.shown[key] then old, when = key, tex.gen end
		end
		if old then
			local tex = self.all[old]
			self.all[old] = nil
			tex.cut, tex.look, tex.grey_ = nil, nil, nil
			tex:SetDrawLayer("ARTWORK")
			tex:SetVertexColor(1, 1, 1)
			return tex
		end
	end
	self.count = self.count + 1
	return self.frame:CreateTexture(nil, "ARTWORK")
end

-- a picture's texture; nil while it has to wait for its turn, or if the client can't read it
function Sheet:Get(key, file, cost)
	local tex = self.all[key]
	if tex == nil then
		if left < cost then
			waiting = true
			return nil
		end
		left = left - cost
		tex = self:New()
		if tex:SetTexture(file) then
			Layers.made = Layers.made + 1
			tex:SetTexCoord(0, 1, 0, 1)
			tex.key, tex.gen, tex.alpha_ = key, gen, nil
		else
			tex:Hide()             -- (the client would draw it plain green)
			tex, Layers.failed = false, Layers.failed + 1
		end
		self.all[key] = tex
	end
	return tex or nil
end

-- shows it over a rectangle of the map (moving the map changes only its place, which takes that of the one it had)
function Sheet:Place(tex, view, x0, y0, x1, y1)
	local px, py = view:ToScreen(x0, y0)
	tex:SetPoint("TOPLEFT", self.frame, "TOPLEFT", px, -py)
	local w, h = (x1 - x0) * view.scale, (y1 - y0) * view.scale
	if tex.w_ ~= w then
		tex.w_ = w
		tex:SetWidth(w)
	end
	if tex.h_ ~= h then
		tex.h_ = h
		tex:SetHeight(h)
	end
	self:Use(tex)
end

-- (after its colour, which takes the alpha with it)
function Sheet:Alpha(tex, alpha)
	if tex.alpha_ == alpha then return end
	tex.alpha_ = alpha
	tex:SetAlpha(alpha)
end

-- shows it where it is
function Sheet:Use(tex)
	tex.gen = gen
	if not self.shown[tex.key] then
		self.shown[tex.key] = tex
		tex:Show()
	end
end

function Sheet:Tidy()
	for key, tex in pairs(self.shown) do
		if tex.gen ~= gen then
			tex:Hide()
			self.shown[key] = nil
		end
	end
end

--------------------------------------------------------------------------------
-- the layers
--------------------------------------------------------------------------------
local world, lands, far, stain, near, under, underGrey, over, overGrey, shore, fog, inside, cities, caves, banners, names
-- (Northrend's lie on Azeroth's sea, over its own)
ns.Tiles.north, ns.Tiles.northShore = ns.Northrend.tiles.near, ns.Northrend.tiles.shore
local tiles, listed = { azeroth = ns.Tiles, outland = ns.Outland.tiles }, { azeroth = {}, outland = {} }

function Layers.Create(canvas)
	world, lands, far = NewSheet(canvas, 1), NewSheet(canvas, 2), NewSheet(canvas, 3)
	stain, near = NewSheet(canvas, 4), NewSheet(canvas, 5, 140)
	under, underGrey = NewSheet(canvas, 6, 120), NewSheet(canvas, 7, 120)
	over, overGrey = NewSheet(canvas, 8, 60), NewSheet(canvas, 9, 60)
	shore = NewSheet(canvas, 10, 60)
	fog, inside, cities = NewSheet(canvas, 11), NewSheet(canvas, 12), NewSheet(canvas, 13)
	caves = NewSheet(canvas, 14, 60)
	banners = NewSheet(canvas, 15)
	names = NewSheet(canvas, 16)
	ns.Places.Create(canvas, 16)
	Layers.top = canvas:GetFrameLevel() + 17
	for world, kinds in pairs(tiles) do
		for kind, t in pairs(kinds) do
			listed[world][kind] = {}
			for _, key in ipairs(t.list) do listed[world][kind][key] = true end
		end
	end
end

-- at: where in `range` it begins
local function Ramp(x, range, at)
	at = at or 1
	return math.max(0, math.min(1, (x - range[at]) / (range[at + 1] - range[at])))
end

-- how many times the whole map's view this is
local function Times(view) return view:Times() end

-- how much the zones' own maps show
function Layers.ZonesAlpha(times)
	return HINT * Ramp(times, HINT_IN[place]) + (1 - HINT) * Ramp(times, ZONES_IN[place])
end

-- the open sea's mottling, in two sizes, the wider giving way to the finer as you zoom in
local function DrawStain(view, x0, y0, x1, y1)
	local most = STAIN * Ramp(view.scale, STAIN_IN)
	if most <= 0 then return end
	local octave = math.log(ns.SeaSize * view.scale / STAIN_PX) / math.log(2)
	local whole = math.floor(octave)
	local n = 0
	for finer = 0, 1 do
		local alpha = most * (finer == 1 and octave - whole or 1 - (octave - whole))
		local size = ns.SeaSize / 2 ^ (whole + finer)
		if alpha > 0.01 then
			for i = math.floor(x0 / size), math.floor(x1 / size) do
				for j = math.floor(y0 / size), math.floor(y1 / size) do
					n = n + 1
					local tex = stain:Get(n, MEDIA .. "Stain", 0)
					if tex then
						stain:Alpha(tex, alpha)
						stain:Place(tex, view, i * size, j * size, (i + 1) * size, (j + 1) * size)
					end
				end
			end
		end
	end
end

local FOLDERS = { world = "World", lands = "Lands", far = "Far", near = "Tiles", shore = "Shore", north = "Northrend\\Tiles", northShore = "Northrend\\Shore" }

-- draws a kind's tiles in view; how many are still to come. alpha: nil to only load them
local function DrawKind(view, kind, sheet, alpha, x0, y0, x1, y1)
	if not tiles[place][kind] then return 0 end      -- (Outland's own map is all there's under it)
	local size, there, missing = tiles[place][kind].size, listed[place][kind], 0
	local more = ELSE[place] or ELSE[kind] or 0
	for i = math.max(0, math.floor(x0 / size)), math.floor(x1 / size) do
		for j = math.max(0, math.floor(y0 / size)), math.floor(y1 / size) do
			if there[i * 256 + j] then
				local key = i * 256 + j + more
				local tex = sheet.all[key]
				-- (its file's name is only put together to load it)
				if tex == nil then tex = sheet:Get(key, PREFIX[place] .. FOLDERS[kind] .. "\\" .. i .. "_" .. j, 4) end
				if tex then
					if tex.cut ~= key then
						tex.cut = key
						tex:SetTexCoord(EDGE, 1 - EDGE, EDGE, 1 - EDGE)
					end
					if alpha then
						sheet:Alpha(tex, alpha)
						sheet:Place(tex, view, i * size, j * size, (i + 1) * size, (j + 1) * size)
					else
						tex.gen = gen
					end
				elseif sheet.all[key] == nil then
					missing = missing + 1
				end
			end
		end
	end
	return missing
end

-- what's under everything. What hides all under it comes first; what's faint, only after what's under it is in
local function DrawBase(view, zones, x0, y0, x1, y1)
	-- (Outland's fine pictures are few enough to do from the first: it has no coarse ones)
	local kind = tiles[place].far and "far" or "near"
	if zones == 1 and DrawKind(view, kind, far, 1, x0, y0, x1, y1) == 0 then return end
	local alpha = Ramp(Times(view), LANDS_IN)
	if alpha < 1 or DrawKind(view, "lands", lands, 1, x0, y0, x1, y1) > 0 then
		DrawKind(view, "world", world, 1, x0, y0, x1, y1)
		if alpha > 0 and alpha < 1 then DrawKind(view, "lands", lands, alpha, x0, y0, x1, y1) end
	end
	if zones > 0 and zones < 1 then DrawKind(view, kind, far, zones, x0, y0, x1, y1) end
end

-- the zones' fine pictures, and the mottling between them and the coarse ones, whose land it mustn't lie on
local stained = false
local NEARS, SHORES = { "near", "north" }, { "shore", "northShore" }
local function DrawNear(view, x0, y0, x1, y1)
	if not tiles[place].far then return end           -- (they're in already)
	local missing = 0
	if view.scale >= NEAR_FROM then
		for _, kind in ipairs(NEARS) do
			missing = missing + DrawKind(view, kind, near, 1, x0 - AHEAD, y0 - AHEAD, x1 + AHEAD, y1 + AHEAD)
		end
	end
	stained = missing == 0 or stained and missing <= 2
	if stained then DrawStain(view, x0, y0, x1, y1) end
end

-- each zone's shades there still are, worked out once and again when more of it has been explored
local shades = {}
ns.Explored.OnChange(function(zone) shades[zone] = nil end)

local function Shades(zone)
	local list = { l = math.huge, t = math.huge, r = -math.huge, b = -math.huge }      -- (and round them all)
	local x0, y0, x1, y1 = ns.Geometry.Rect(zone)
	local kx, ky, MEDIA = (x1 - x0) / 1002, (y1 - y0) / 668, Of(ns.Zones[zone], 2)
	local function Add(file, u, v, l, t, r, b)
		list[#list + 1] = { dark = MEDIA .. "Fog\\" .. file, bare = u and MEDIA .. "Bare\\" .. file, u = u or 1, v = v or 1, l = l, t = t, r = r, b = b }
		list.l, list.t, list.r, list.b = math.min(list.l, l), math.min(list.t, t), math.max(list.r, r), math.max(list.b, b)
	end
	for key, piece in pairs(ns.Fog[zone]) do
		if key == "border" then
			if not ns.Explored.Any(zone) then Add(piece[1], nil, nil, piece[2], piece[3], piece[4], piece[5]) end
		elseif not ns.Explored.Has(zone, key) then
			local w, h, x, y = key:match("(%d+):(%d+):(%d+):(%d+)")
			local l, t = x0 + x * kx, y0 + y * ky
			Add(piece[1], piece[2], piece[3], l, t, l + w * kx, t + h * ky)
		end
	end
	return list
end

-- unexplored: darker, or as the zone's own map is before anyone's been there
local NONE = {}
local function DrawFog(view, zones, x0, y0, x1, y1)
	local how = ns.Get("unexplored")
	if how == "show" or zones <= 0 then return end
	local hide = how == "hide"
	for zone in pairs(ns.Fog) do
		local list = shades[zone]
		if not list and ns.Geometry.WorldAt(ns.Zones[zone][2]) == place then
			list = Shades(zone)
			shades[zone] = list
		end
		for _, s in ipairs(list and list.l < x1 and list.r > x0 and list.t < y1 and list.b > y0 and list or NONE) do
			local file = hide and s.bare or not hide and s.dark
			if file and s.l < x1 and s.r > x0 and s.t < y1 and s.b > y0 then
				local tex = fog:Get(file, file, 1)
				if tex then
					if not hide and not tex.dark then
						tex.dark = true
						tex:SetTexCoord(0, s.u, 0, s.v)
						tex:SetVertexColor(SHADE[1], SHADE[2], SHADE[3])
					end
					fog:Alpha(tex, zones)
					fog:Place(tex, view, s.l, s.t, s.r, s.b)
				end
			end
		end
	end
end

-- how much of the game's own view there is in the cities, whose maps stay longer than the zones'
function Layers.CityOut(times)
	return ns.Get("terrain") and Ramp(times, CITY_OUT) or 0
end

local function CityIn(name, scale) return Ramp(scale, ns.Cities[name].early and CITY_EARLY or CITY) end

function Layers.CityAlpha(name, scale, times)
	return CityIn(name, scale) * (1 - Layers.CityOut(times))
end

-- how much of its zone's banner for it shows, however far out
function Layers.BannerAlpha(name, scale)
	local at = ns.Cities[name].early and CITY_EARLY or CITY
	return 1 - Ramp(scale, at, 3)
end

local function DrawBanners(view, zones, x0, y0, x1, y1)
	local how = ns.Get("unexplored")
	for name, c in pairs(ns.Cities) do
		local b = c.banner
		local alpha = b and zones * Layers.BannerAlpha(name, view.scale) or 0
		-- (it's part of its zone's map: dark or hidden with it)
		local known = how == "show" or b and ns.Explored.Any(b.zone)
		if alpha > 0 and (known or how == "dark") and b[1] < x1 and b[3] > x0 and b[2] < y1 and b[4] > y0 then
			local tex = banners:Get(name, MEDIA .. "Banners\\" .. name, 2)
			if tex then
				local light = known and 1 or 0.4
				if tex.light ~= light then
					tex.light = light
					tex:SetTexCoord(0, b[5], 0, b[6])
					tex:SetVertexColor(light, light, light)
					tex.alpha_ = nil
				end
				banners:Alpha(tex, alpha)
				banners:Place(tex, view, b[1], b[2], b[3], b[4])
			end
		end
	end
end

local pieces = {}                            -- [folder .. city] = its pieces' names
local function DrawCity(view, sheet, folder, name, c, alpha)
	local w, h = (c[3] - c[1]) * 256 / 1002, (c[4] - c[2]) * 256 / 668
	local keys = pieces[folder .. name]
	if not keys then
		keys = {}
		for n = 1, c.cols * c.rows do keys[n] = folder .. name .. "_" .. n end
		pieces[folder .. name] = keys
	end
	for n = 0, c.cols * c.rows - 1 do
		local key = keys[n + 1]
		local tex = sheet.all[key]
		if tex == nil then tex = sheet:Get(key, Of(c, 1) .. folder .. "\\" .. name .. "_" .. (n + 1), 2) end
		if tex then
			local l, t = c[1] + n % c.cols * w, c[2] + math.floor(n / c.cols) * h
			sheet:Alpha(tex, alpha)
			sheet:Place(tex, view, l, t, l + w, t + h)
		end
	end
end

local function DrawCities(view, x0, y0, x1, y1)
	local out = Layers.CityOut(Times(view))
	local folder = ns.Get("placeNames") and "Plain" or "Cities"         -- (without the painted names, where ours go over it)
	for name, c in pairs(ns.Cities) do
		if c[1] < x1 and c[3] > x0 and c[2] < y1 and c[4] > y0 then
			local alpha = Layers.CityAlpha(name, view.scale, Times(view))
			-- (the terrain is what's over it; in sooner than the map goes, so that never shows between the two)
			if out > 0 and c.inside then DrawCity(view, inside, "Inside", name, c, math.min(1, out * 2)) end
			if alpha > 0 then DrawCity(view, cities, folder, name, c, alpha) end
		end
	end
end

-- each layer's share of a faint map (Fade.lua): most of it is the topmost's that covers the view
function Layers.Thin(at, view)
	local mix = ns.Terrain.Mix(Times(view))
	local fine = view.scale >= NEAR_FROM and tiles[place].far
	local under_ = 1 - 0.7 * math.min(1, mix / 0.8)         -- (the painted map's, under the terrain)
	local function Part(sheet, part) sheet.frame:SetAlpha(ns.Fade.Share(at, part)) end
	for _, sheet in ipairs({ world, lands, far }) do Part(sheet, under_ * (fine and 0.6 or 1)) end
	Part(near, under_ * 0.4)
	for _, sheet in ipairs({ under, underGrey, over, overGrey }) do Part(sheet, 0.7) end
	for _, sheet in ipairs({ shore, fog, inside, cities, caves }) do Part(sheet, 0.5) end
end

-- on a faint map the open sea, which has no shore of its own, would let more through than the sea by it, in squares: there
-- the coarse picture's piece goes in its place
local function FillShore(view, alpha, x0, y0, x1, y1)
	local near, coarse, there = tiles[place].shore, tiles[place].far, listed[place].shore
	if not (near and coarse) then return end
	local size, times = near.size, coarse.size / near.size
	for i = math.max(0, math.floor(x0 / size)), math.floor(x1 / size) do
		for j = math.max(0, math.floor(y0 / size)), math.floor(y1 / size) do
			local a, b = math.floor(i / times), math.floor(j / times)
			if not there[i * 256 + j] and listed[place].far[a * 256 + b] and not ns.Geometry.ZoneAt((i + 0.5) * size, (j + 0.5) * size) then
				local tex = shore:Get("sea" .. i * 256 + j, MEDIA .. "Far\\" .. a .. "_" .. b, 0)
				if tex then
					local u, v, step = EDGE + (i / times - a) * (1 - 2 * EDGE), EDGE + (j / times - b) * (1 - 2 * EDGE), (1 - 2 * EDGE) / times
					tex.cut = nil
					tex:SetTexCoord(u, u + step, v, v + step)
					shore:Alpha(tex, alpha)
					shore:Place(tex, view, i * size, j * size, (i + 1) * size, (j + 1) * size)
				end
			end
		end
	end
end

-- loads what a zoom in is on its way to, with what's left of this frame's share, so it's there when the map is
local function LoadAhead(view)
	if left <= 0 or view.target <= view.scale * 1.01 then return end
	local x0, y0, x1, y1 = view:Ahead()
	if tiles[place].far and view.target >= NEAR_FROM then
		for _, kind in ipairs(NEARS) do DrawKind(view, kind, near, nil, x0, y0, x1, y1) end
	end
	if ns.Terrain.Mix(view:Times(view.target)) > 0 then
		ns.Terrain.Load(x0, y0, x1, y1, under, underGrey, over, overGrey, gen)
		for _, kind in ipairs(SHORES) do DrawKind(view, kind, shore, nil, x0, y0, x1, y1) end
	end
end

-- how much of a zone's or city's names shows
local function NamesAlpha(view, name)
	if ns.Cities[name] then return math.max(CityIn(name, view.scale), Layers.CityOut(Times(view))) end
	return Ramp(ns.Terrain.Mix(Times(view)), PLACES_IN)
end

-- draws the view; true if there's more to load, so it has to be drawn again
function Layers.Draw(view)
	left, waiting, gen = BUDGET, false, gen + 1
	place = ns.Geometry.WorldAt(view.x)
	local x0, y0 = view:ToWorld(0, 0)
	local x1, y1 = view:ToWorld(view.w, view.h)
	local zones = Layers.ZonesAlpha(Times(view))
	DrawBase(view, zones, x0, y0, x1, y1)
	DrawFog(view, zones, x0, y0, x1, y1)           -- (before the finer pictures: it hides what isn't explored)
	if zones == 1 then DrawNear(view, x0, y0, x1, y1) else stained = false end
	ns.Terrain.Draw(view, under, underGrey, over, overGrey)
	-- (it's in the terrain's colours: it comes in with it, though sooner, as the terrain's own sea is under it)
	local mix = ns.Terrain.Mix(Times(view))
	if mix > 0 then
		for _, kind in ipairs(SHORES) do DrawKind(view, kind, shore, math.min(1, mix / SHORE_IN), x0, y0, x1, y1) end
		if ns.Fade.at < 1 then FillShore(view, math.min(1, mix / SHORE_IN), x0, y0, x1, y1) end
	end
	DrawCities(view, x0, y0, x1, y1)
	ns.Under.Draw(view, caves, x0, y0, x1, y1)
	if zones > 0 then DrawBanners(view, zones, x0, y0, x1, y1) end
	ns.Names.Draw(view, Times(view), names)
	ns.Places.Draw(view, ns.Get("placeNames") and NamesAlpha)
	LoadAhead(view)
	for _, sheet in ipairs(sheets) do sheet:Tidy() end
	return waiting
end
