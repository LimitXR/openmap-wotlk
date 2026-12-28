-- What the map is drawn from, bottom to top: the sea, the zones' joined pictures (coarse ones zoomed out),
-- the terrain, the dark over what isn't explored, the city maps.

local _, ns = ...

local Layers = { made = 0, failed = 0 }
ns.Layers = Layers

local MEDIA = "Interface\\AddOns\\OpenMap\\Media\\"
local EDGE = 1 / 512                         -- the px of a tile's picture past its square
local NEAR_FROM = 5                          -- the scale from which the fine pictures are used
local CITY_FROM, CITY_FULL = 8, 14           -- ... and where a city's map comes in
local CITY_MIX = 0.5                         -- the most of it left where the terrain has taken over
local BURIED = { Ironforge = true, Undercity = true, TheExodar = true }    -- (their terrain is what's above them)
local BUDGET = 16                            -- what may be loaded in one frame: a 512 px picture costs 4, 256 px 2
local SHADE, PAPER = { 13 / 255, 15 / 255, 20 / 255 }, { 0.58, 0.42, 0.12 }
local HIDE_LAYERS = 3                        -- the same shade over itself hides what's under it

local left, waiting, gen = 0, false, 0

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
		for key, tex in pairs(self.all) do
			if tex and not self.shown[key] then
				self.all[key] = nil
				return tex
			end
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
			tex.key = key
		else
			tex:Hide()             -- (the client would draw it plain green)
			tex, Layers.failed = false, Layers.failed + 1
		end
		self.all[key] = tex
	end
	return tex or nil
end

-- a plain colour's
function Sheet:Fill(key, r, g, b)
	local tex = self.all[key]
	if not tex then
		tex = self:New()
		tex:SetVertexColor(1, 1, 1)
		tex:SetTexture(r, g, b, 1)
		tex.key = key
		self.all[key] = tex
	end
	return tex
end

-- shows it over a rectangle of the map
function Sheet:Place(tex, view, x0, y0, x1, y1)
	local px, py = view:ToScreen(x0, y0)
	tex:ClearAllPoints()
	tex:SetPoint("TOPLEFT", self.frame, "TOPLEFT", px, -py)
	tex:SetWidth((x1 - x0) * view.scale)
	tex:SetHeight((y1 - y0) * view.scale)
	self:Use(tex)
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
local sea, far, near, under, over, fog, cities
local seaScale
local seaBackdrop = { bgFile = MEDIA .. "Sea", tile = true, tileSize = 1 }
local listed = {}

function Layers.Create(canvas)
	sea = CreateFrame("Frame", nil, canvas)
	sea:SetFrameLevel(canvas:GetFrameLevel() + 1)
	far, near = NewSheet(canvas, 2), NewSheet(canvas, 3, 140)
	under, over = NewSheet(canvas, 4, 120), NewSheet(canvas, 5, 60)
	fog, cities = NewSheet(canvas, 6), NewSheet(canvas, 7)
	Layers.top = canvas:GetFrameLevel() + 8
	for kind, t in pairs(ns.Tiles) do
		listed[kind] = {}
		for _, key in ipairs(t.list) do listed[kind][key] = true end
	end
end

local function DrawSea(view)
	local size = ns.SeaSize
	if seaScale ~= view.scale then
		seaScale = view.scale
		seaBackdrop.tileSize = size * view.scale
		sea:SetBackdrop(seaBackdrop)
	end
	local x, y = view:ToWorld(0, 0)
	local over_ = size * view.scale
	sea:ClearAllPoints()
	sea:SetPoint("TOPLEFT", sea:GetParent(), "TOPLEFT", -(x % size) * view.scale, (y % size) * view.scale)
	sea:SetWidth(view.w + over_)
	sea:SetHeight(view.h + over_)
end

-- fn(key, i, j) for each of a kind's tiles in view
local function InView(kind, x0, y0, x1, y1, fn)
	local size = ns.Tiles[kind].size
	for i = math.max(0, math.floor(x0 / size)), math.floor(x1 / size) do
		for j = math.max(0, math.floor(y0 / size)), math.floor(y1 / size) do
			if listed[kind][i * 256 + j] then fn(i * 256 + j, i, j) end
		end
	end
end

local function DrawTiles(view, x0, y0, x1, y1)
	local function Draw(kind, sheet, folder)
		local size = ns.Tiles[kind].size
		InView(kind, x0, y0, x1, y1, function(key, i, j)
			local tex = sheet:Get(key, MEDIA .. folder .. "\\" .. i .. "_" .. j, 4)
			if tex then
				tex:SetTexCoord(EDGE, 1 - EDGE, EDGE, 1 - EDGE)
				sheet:Place(tex, view, i * size, j * size, (i + 1) * size, (j + 1) * size)
			end
		end)
	end
	local whole = view.scale >= NEAR_FROM
	if whole then
		InView("near", x0, y0, x1, y1, function(key) if near.all[key] == nil then whole = false end end)
	end
	-- (the coarse ones under the fine until all of those are in; not after: their soft edges would show twice)
	if not whole then Draw("far", far, "Far") end
	if view.scale >= NEAR_FROM then Draw("near", near, "Tiles") end
end

-- each zone's shades there still are, worked out once and again when more of it has been explored
local shades = {}
ns.Explored.OnChange(function(zone) shades[zone] = nil end)

local function Shades(zone)
	local list = {}
	local x0, y0, x1, y1 = ns.Geometry.Rect(zone)
	local kx, ky = (x1 - x0) / 1002, (y1 - y0) / 668
	local function Add(file, u, v, l, t, r, b)
		local keys = {}
		for n = 1, HIDE_LAYERS do keys[n] = file .. n end
		list[#list + 1] = { path = MEDIA .. "Fog\\" .. file, keys = keys, u = u, v = v, l = l, t = t, r = r, b = b }
	end
	for key, piece in pairs(ns.Fog[zone]) do
		if key == "border" then
			if not ns.Explored.Any(zone) then Add(piece[1], 1, 1, piece[2], piece[3], piece[4], piece[5]) end
		elseif not ns.Explored.Has(zone, key) then
			local w, h, x, y = key:match("(%d+):(%d+):(%d+):(%d+)")
			local l, t = x0 + x * kx, y0 + y * ky
			Add(piece[1], piece[2], piece[3], l, t, l + w * kx, t + h * ky)
		end
	end
	return list
end

local function DrawFog(view, x0, y0, x1, y1)
	local how = ns.Get("unexplored")
	if how == "show" then return end
	local colour, copies = SHADE, 1
	if how == "hide" then colour, copies = PAPER, HIDE_LAYERS end
	for zone in pairs(ns.Fog) do
		local list = shades[zone]
		if not list then
			list = Shades(zone)
			shades[zone] = list
		end
		for _, s in ipairs(list) do
			if s.l < x1 and s.r > x0 and s.t < y1 and s.b > y0 then
				local first
				for n = 1, copies do
					local tex = fog:Get(s.keys[n], s.path, 1)
					if not tex then break end
					if tex.how ~= how then
						tex.how = how
						tex:SetTexCoord(0, s.u, 0, s.v)
						tex:SetVertexColor(colour[1], colour[2], colour[3])
						if first then tex:SetAllPoints(first) end
					end
					if first then
						fog:Use(tex)         -- (lies over the first, and goes where it goes)
					else
						first = tex
						fog:Place(tex, view, s.l, s.t, s.r, s.b)
					end
				end
			end
		end
	end
end

function Layers.CityAlpha(name, scale)
	local alpha = math.max(0, math.min(1, (scale - CITY_FROM) / (CITY_FULL - CITY_FROM)))
	if BURIED[name] then return alpha end
	return alpha * (1 - (1 - CITY_MIX) * math.min(1, ns.Terrain.Mix(scale) / 0.85))
end

local function DrawCities(view, x0, y0, x1, y1)
	for name, c in pairs(ns.Cities) do
		local alpha = Layers.CityAlpha(name, view.scale)
		if alpha > 0 and c[1] < x1 and c[3] > x0 and c[2] < y1 and c[4] > y0 then
			local w, h = (c[3] - c[1]) * 256 / 1002, (c[4] - c[2]) * 256 / 668
			for n = 0, c.cols * c.rows - 1 do
				local file = name .. "_" .. (n + 1)
				local tex = cities:Get(file, MEDIA .. "Cities\\" .. file, 2)
				if tex then
					local l, t = c[1] + n % c.cols * w, c[2] + math.floor(n / c.cols) * h
					tex:SetAlpha(alpha)
					cities:Place(tex, view, l, t, l + w, t + h)
				end
			end
		end
	end
end

-- draws the view; true if there's more to load, so it has to be drawn again
function Layers.Draw(view)
	left, waiting, gen = BUDGET, false, gen + 1
	local x0, y0 = view:ToWorld(0, 0)
	local x1, y1 = view:ToWorld(view.w, view.h)
	DrawSea(view)
	DrawTiles(view, x0, y0, x1, y1)
	ns.Terrain.Draw(view, under, over)
	DrawFog(view, x0, y0, x1, y1)
	DrawCities(view, x0, y0, x1, y1)
	for _, sheet in ipairs(sheets) do sheet:Tidy() end
	return waiting
end
