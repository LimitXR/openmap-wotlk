-- Work spread over frames, so a lot of it doesn't make the game stutter.

local _, ns = ...

local jobs = {}
local frame = CreateFrame("Frame")
frame:Hide()

-- fn(items) with up to perFrame items of a list each frame, then done(). While ready() is false it waits.
function ns.Slice(list, perFrame, fn, done, ready)
	jobs[#jobs + 1] = { list = list, at = 1, n = perFrame, fn = fn, done = done, ready = ready }
	frame:Show()
end

frame:SetScript("OnUpdate", function()
	for k = #jobs, 1, -1 do
		local job = jobs[k]
		if not job.ready or job.ready() then
			local items = {}
			for i = job.at, math.min(job.at + job.n - 1, #job.list) do items[#items + 1] = job.list[i] end
			job.at = job.at + job.n
			if job.at > #job.list then table.remove(jobs, k) end
			if #items > 0 then job.fn(items) end
			if job.at > #job.list and job.done then job.done() end
		end
	end
	if #jobs == 0 then frame:Hide() end
end)
