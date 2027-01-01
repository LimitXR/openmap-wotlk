-- The places' names over the terrain and on the cities' maps, in the game's font and at one size: the ones painted on the
-- zones' maps go when the terrain comes in, and the cities' are too small to read. Only if the player asks for them. Where they go is Data/Places.lua's; one that would run into another waits until
-- there's room.

local _, ns = ...

local Places = {}
ns.Places = Places

local SIZE, GAP = 14, 3                      -- the letters, and the least between two names (screen px)
local SAME = 160                             -- two of the same name (one place, on two zones' maps) this near are shown once (screen px)
local TITLE = { 31, 170 }                    -- where the zone's name is over the map: how far down, and half its width (screen px)
local COLOUR = { 1, 0.86, 0.52 }
local DARK = 0.55                            -- how much of one shows where the map is dark, being unexplored
local frame
local made, shown = {}, {}

function Places.Create(canvas, level)
	frame = CreateFrame("Frame", nil, canvas)
	frame:SetAllPoints(canvas)
	frame:SetFrameLevel(canvas:GetFrameLevel() + level)
end

local function Text(place)
	local fs = made[place]
	if not fs then
		fs = frame:CreateFontString(nil, "OVERLAY")
		fs:SetFont(STANDARD_TEXT_FONT, SIZE, "OUTLINE")
		fs:SetTextColor(COLOUR[1], COLOUR[2], COLOUR[3])
		fs:SetShadowColor(0, 0, 0, 0.8)
		fs:SetShadowOffset(1, -1)
		fs:SetText(place[1])
		fs.half = fs:GetStringWidth() / 2 + GAP
		fs:Hide()
		made[place] = fs
	end
	return fs
end

local taken, used = {}, 0
local function Free(name, x, y, half)
	for i = 1, used, 4 do
		if taken[i + 3] == name and math.abs(taken[i] - x) < SAME and math.abs(taken[i + 1] - y) < SAME then return false end
		if math.abs(taken[i] - x) < taken[i + 2] + half and math.abs(taken[i + 1] - y) < SIZE + GAP then return false end
	end
	return true
end

-- alpha(view, zone or city): how much of its names shows; false: none of any
function Places.Draw(view, alpha)
	if not alpha and not next(shown) then return end
	taken[1], taken[2], taken[3], taken[4], used = view.w / 2, TITLE[1], TITLE[2], "", 4
	local gen = (Places.gen or 0) + 1
	Places.gen = gen
	local how = ns.Get("unexplored")
	for zone, list in pairs(alpha and ns.PlaceNames or {}) do
		local x0, y0, x1, y1 = ns.Geometry.Rect(zone)
		local left, top = view:ToScreen(x0, y0)
		local right, bottom = view:ToScreen(x1, y1)
		local most = right > 0 and bottom > 0 and left < view.w and top < view.h and alpha(view, zone) or 0
		if most > 0 then
			for _, place in ipairs(list) do
				local x, y = view:ToScreen(place[2], place[3])
				local known = how == "show" or not place[4] or ns.Explored.Has(zone, place[4])
				-- (those just off the edge take their room too: none comes and goes as the map is moved)
				if (known or how == "dark") and x > -120 and y > -20 and x < view.w + 120 and y < view.h + 20 then
					local fs = Text(place)
					if Free(place[1], x, y, fs.half) then
						taken[used + 1], taken[used + 2], taken[used + 3], taken[used + 4] = x, y, fs.half, place[1]
						used = used + 4
						fs:SetPoint("CENTER", frame, "TOPLEFT", x, -y)
						local light = known and most or most * DARK
						if fs.light ~= light then
							fs.light = light
							fs:SetAlpha(light)
						end
						fs.gen = gen
						if not shown[place] then
							shown[place] = fs
							fs:Show()
						end
					end
				end
			end
		end
	end
	for place, fs in pairs(shown) do
		if fs.gen ~= gen then
			fs:Hide()
			shown[place] = nil
		end
	end
end
