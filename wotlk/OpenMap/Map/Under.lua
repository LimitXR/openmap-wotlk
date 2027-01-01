-- Caves, in from the ground over them (upstream's Map/Close.lua, its `underground`): zoom right in on one and the surface
-- dims as the cave comes up where it is; zoom back out and it sinks. Where they lie is in Data/Caves.lua.

local _, ns = ...

local Under = {}
ns.Under = Under

local CAVES = "Interface\\AddOns\\OpenMap\\Media\\Caves\\"
-- how many times a cave's longer way the view is, where it's all up and where it starts to; and what it waits for, of the
-- closest the zoom goes elsewhere: none comes up before that, or a big one would hide the ground you're looking at (upstream's
-- do, from 0.6 to 0.8 of it)
local FULL, START = 1.8, 4
local WAIT = { 1.02, 1.35 }
local OPEN = { 0.6, 0.8 }                    -- ... and what's deep but in no cave's picture
local FITS = 1.1                             -- ... and where the zoom ends over one,
local SHARP = 350                            -- or the scale its picture is four times its own size at
local MARGIN = 0.25                          -- of its size, round it, that counts as over it for that
local FOCUS = { 0.35, 0.8 }                  -- how far off the middle one still dims the ground, of half the view
local DIM, DARK = 0.45, { 0.05, 0.035, 0.02 }

-- a picture's pieces one way: { where it begins, px, its file's side }, each with a px more at both ends (caves.py's)
local function Cuts(px)
	local out, at = {}, 0
	while at < px do
		local left, side = px - at, 512
		while side > 64 and side / 2 - 2 + (left > side / 2 - 2 and side / 4 - 2 or 0) >= left do side = side / 2 end
		out[#out + 1] = { at, math.min(side - 2, left), side }
		at = at + side - 2
	end
	return out
end
Under.Cuts = Cuts

local function Smooth(x, from, to)
	local t = math.max(0, math.min(1, (x - from) / (to - from)))
	return t * t * (3 - 2 * t)
end

-- the view's size over the cave's, its longer way
local function Fill(view, c, scale) return math.min(view.w / (c[5] - c[3]), view.h / (c[6] - c[4])) / scale end

-- not under land that's hidden for not being explored
local function Hidden(c)
	if ns.Get("unexplored") ~= "hide" then return false end
	local zone = ns.Geometry.ZoneAt((c[3] + c[5]) / 2, (c[4] + c[6]) / 2)
	return zone and ns.Fog[zone] and not ns.Explored.Any(zone) or false
end

-- the smallest cave at a spot, with that much of its size round it
function Under.At(x, y, margin)
	if not ns.Get("caves") then return nil end
	local best, area
	for _, c in ipairs(ns.Caves) do
		local w, h = c[5] - c[3], c[6] - c[4]
		local mx, my = w * (margin or 0), h * (margin or 0)
		if x >= c[3] - mx and x <= c[5] + mx and y >= c[4] - my and y <= c[6] + my and (not area or w * h < area) and not Hidden(c) then
			best, area = c, w * h
		end
	end
	return best
end

-- the closest the zoom may go there, or nil where there's no cave
function Under.Closest(view, x, y)
	local c = Under.At(x, y, MARGIN)
	return c and math.max(math.min(Fill(view, c, FITS), SHARP), Fill(view, c, FULL), WAIT[2] * view:Most())
end

-- the scale at which the cave there is all up, or nil
function Under.Scale(view, x, y)
	local c = Under.At(x, y)
	return c and math.max(Fill(view, c, FULL), WAIT[2] * view:Most())
end

-- how much of a cave shows
function Under.Alpha(view, c)
	return (1 - Smooth(Fill(view, c, view.scale), FULL, START)) * Smooth(view.scale / view:Most(), WAIT[1], WAIT[2])
end

-- how much of what's deep under a spot shows: the cave it's in, or, where there's none, by the zoom alone
local holds = {}
function Under.Deep(view, x, y)
	if not ns.Get("caves") then return 0 end
	local key = x * 1e4 + y
	if holds[key] == nil then
		local area
		holds[key] = false
		for _, c in ipairs(ns.Caves) do
			local a = (c[5] - c[3]) * (c[6] - c[4])
			if x >= c[3] and x <= c[5] and y >= c[4] and y <= c[6] and (not area or a < area) then holds[key], area = c, a end
		end
	end
	local c = holds[key]
	if not c then return Smooth(view.scale / view:Most(), OPEN[1], OPEN[2]) end
	return Hidden(c) and 0 or Under.Alpha(view, c)
end

-- a cave's pieces in view
local function Place(view, sheet, n, c, alpha, x0, y0, x1, y1)
	c.across, c.down = c.across or Cuts(c[7]), c.down or Cuts(c[8])
	local kx, ky = (c[5] - c[3]) / c[7], (c[6] - c[4]) / c[8]      -- (a px of it on the map)
	for j, v in ipairs(c.down) do
		for i, u in ipairs(c.across) do
			local l, t = c[3] + u[1] * kx, c[4] + v[1] * ky
			local r, b = l + u[2] * kx, t + v[2] * ky
			local at = (i - 1) * 100 + j - 1
			if l < x1 and r > x0 and t < y1 and b > y0 and not (c[9] and c[9][at]) then
				local key = n * 10000 + at
				local tex = sheet.all[key]
				if tex == nil then tex = sheet:Get(key, CAVES .. c[2] .. "_" .. (i - 1) .. "_" .. (j - 1), 2) end
				if tex then
					if tex.cut ~= key then
						tex.cut = key
						tex:SetTexCoord(1 / u[3], (u[2] + 1) / u[3], 1 / v[3], (v[2] + 1) / v[3])
					end
					sheet:Alpha(tex, alpha)
					sheet:Place(tex, view, l, t, r, b)
				end
			end
		end
	end
end

-- sheet: Layers.lua's for them
function Under.Draw(view, sheet, x0, y0, x1, y1)
	if not ns.Get("caves") or view.scale <= WAIT[1] * view:Most() then return end
	local focus = 0
	for i, c in ipairs(ns.Caves) do
		if c[3] < x1 and c[5] > x0 and c[4] < y1 and c[6] > y0 then
			local alpha = Under.Alpha(view, c)
			if alpha > 0.01 and not Hidden(c) then
				Place(view, sheet, i, c, alpha, x0, y0, x1, y1)
				-- (only the one in the middle dims the ground, or moving about would darken the whole map)
				local off = math.max(math.abs((c[3] + c[5]) / 2 - view.x) / (x1 - x0), math.abs((c[4] + c[6]) / 2 - view.y) / (y1 - y0)) * 2
				focus = math.max(focus, alpha * (1 - Smooth(off, FOCUS[1], FOCUS[2])))
			end
		end
	end
	local dark = focus > 0.01 and sheet:Get("dark", "Interface\\Buttons\\WHITE8X8", 0)
	if dark then
		if dark.cut ~= "dark" then
			dark.cut = "dark"
			dark:SetDrawLayer("BACKGROUND")
			dark:SetVertexColor(DARK[1], DARK[2], DARK[3])
		end
		sheet:Alpha(dark, DIM * focus)
		sheet:Place(dark, view, x0, y0, x1, y1)
	end
end
