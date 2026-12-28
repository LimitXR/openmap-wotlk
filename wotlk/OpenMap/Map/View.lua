-- What part of the map is on screen: its centre (map units) and scale (screen px per map unit).
-- Screen px run from the view's top left corner, y down. Touches no game API.

local _, ns = ...

local View = {}
View.__index = View
ns.View = View

local SPEED = 12         -- how fast a zoom closes in on its target (per second)

-- bounds = { x0, y0, x1, y1 }: the map can't be moved past them. view.max is the closest scale
-- (32: two screen px per px of a baked tile)
function View.New(w, h, bounds)
	local view = setmetatable({ w = w, h = h, bounds = bounds, max = 32 }, View)
	view:CenterOn((bounds[1] + bounds[3]) / 2, (bounds[2] + bounds[4]) / 2, 1)
	return view
end

-- the scale at which the whole of the bounds fits
function View:MinScale()
	local b = self.bounds
	return math.min(self.w / (b[3] - b[1]), self.h / (b[4] - b[2]))
end

function View:ClampScale(scale)
	return math.max(self:MinScale(), math.min(self.max, scale))
end

-- one axis: the view's centre kept inside, or in the middle where the view is the wider
local function Inside(c, half, lo, hi)
	if half * 2 >= hi - lo then return (lo + hi) / 2 end
	return math.max(lo + half, math.min(hi - half, c))
end

function View:Clamp()
	local b = self.bounds
	self.x = Inside(self.x, self.w / 2 / self.scale, b[1], b[3])
	self.y = Inside(self.y, self.h / 2 / self.scale, b[2], b[4])
end

function View:ToWorld(px, py)
	return self.x + (px - self.w / 2) / self.scale, self.y + (py - self.h / 2) / self.scale
end

function View:ToScreen(x, y)
	return (x - self.x) * self.scale + self.w / 2, (y - self.y) * self.scale + self.h / 2
end

function View:CenterOn(x, y, scale)
	self.x, self.y = x, y
	self.scale = self:ClampScale(scale)
	self.target = self.scale
	self:Clamp()
end

-- starts a zoom that keeps what's under (px, py) there; more of them add up
function View:ZoomAt(factor, px, py)
	self.target = self:ClampScale(self.target * factor)
	self.px, self.py = px, py
end

-- moves a zoom on; false once there's nothing left to move
function View:Step(dt)
	if self.scale == self.target then return false end
	local x, y = self:ToWorld(self.px, self.py)
	self.scale = self.target * (self.scale / self.target) ^ math.exp(-SPEED * dt)
	if math.abs(self.scale / self.target - 1) < 0.001 then self.scale = self.target end
	self.x = x - (self.px - self.w / 2) / self.scale
	self.y = y - (self.py - self.h / 2) / self.scale
	self:Clamp()
	return true
end

-- drags the map by screen px; a zoom under way goes on about the same spot of the map
function View:Pan(dx, dy)
	self.x, self.y = self.x - dx / self.scale, self.y - dy / self.scale
	if self.px then self.px, self.py = self.px + dx, self.py + dy end
	self:Clamp()
end

function View:Resize(w, h)
	self.w, self.h = w, h
	self.scale, self.target = self:ClampScale(self.scale), self:ClampScale(self.target)
	if not self.px then self.px, self.py = w / 2, h / 2 end
	self:Clamp()
end
