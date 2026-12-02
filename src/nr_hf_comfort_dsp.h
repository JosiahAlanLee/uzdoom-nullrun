// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>

// Shared high-frequency comfort curve and stereo/mono RBJ shelf filter.
// Clean-room implementation with zero UZDoom/CVar dependencies so it can be
// used identically by NRHeavyDSP, nr_heavy_render, ZMusic streams, OpenAL EFX,
// and standalone DSP tests.

static constexpr double kNRHFComfortPi = 3.14159265358979323846;
static constexpr double kNRHFComfortShelf1Hz = 3500.0;
static constexpr double kNRHFComfortShelf1Slope = 0.75;
static constexpr double kNRHFComfortShelf1MaxCutDb = -12.0;

static constexpr double kNRHFComfortShelf2Hz = 8500.0;
static constexpr double kNRHFComfortShelf2Slope = 0.75;
static constexpr double kNRHFComfortShelf2Knee = 0.4;
static constexpr double kNRHFComfortShelf2MaxCutDb = -4.5;

static constexpr double kNRHFComfortSmoothTimeSec = 0.020;
static constexpr double kNRHFComfortBypassEps = 1e-5;
static constexpr double kNRHFComfortSettleEps = 1e-6;

inline float NRHFComfortClamp(float c)
{
	if (!(c > 0.0f)) return 0.0f; // clamps <= 0 and NaN to 0
	if (c >= 1.0f) return 1.0f;
	return c;
}

inline double NRHFComfortHighKnee(double c)
{
	if (c <= kNRHFComfortShelf2Knee) return 0.0;
	if (c >= 1.0) return 1.0;
	return (c - kNRHFComfortShelf2Knee) / (1.0 - kNRHFComfortShelf2Knee);
}

inline double NRHFComfortShelf1Db(double c)
{
	return kNRHFComfortShelf1MaxCutDb * c;
}

inline double NRHFComfortShelf2Db(double c)
{
	const double t = NRHFComfortHighKnee(c);
	if (t <= 0.0) return 0.0;
	return kNRHFComfortShelf2MaxCutDb * t * std::sqrt(t);
}

// Perceptually matched OpenAL EFX AL_LOWPASS_GAINHF curve.
// Returns exact 1.0f when comfort <= 0.
inline float NRHFComfortGainHF(float comfort)
{
	const float c = NRHFComfortClamp(comfort);
	if (c <= 0.0f) return 1.0f;
	const double t = NRHFComfortHighKnee(double(c));
	const double efxDb = -12.0 * double(c) - 2.0 * t * t;
	const float gain = static_cast<float>(std::pow(10.0, efxDb / 20.0));
	return std::clamp(gain, 0.001f, 1.0f);
}

struct NRHFComfortBiquadCoeffs
{
	double b0 = 1.0, b1 = 0.0, b2 = 0.0;
	double a1 = 0.0, a2 = 0.0;
};

// Public-domain RBJ Audio EQ Cookbook high-shelf biquad design from precomputed cos/sin(w0).
inline NRHFComfortBiquadCoeffs NRHFComfortDesignHighShelfTrig(double cw, double sw, double gainDb, double slope)
{
	if (std::abs(gainDb) < 1e-9 || sw <= 0.0)
		return NRHFComfortBiquadCoeffs{};

	const double A = std::pow(10.0, gainDb / 40.0);
	const double term = (A + 1.0 / A) * (1.0 / slope - 1.0) + 2.0;
	const double alpha = (sw * 0.5) * std::sqrt(std::max(term, 0.0));
	const double sqA2 = 2.0 * std::sqrt(A) * alpha;

	const double aPlus1 = A + 1.0;
	const double aMinus1 = A - 1.0;

	const double b0 = A * (aPlus1 + aMinus1 * cw + sqA2);
	const double b1 = -2.0 * A * (aMinus1 + aPlus1 * cw);
	const double b2 = A * (aPlus1 + aMinus1 * cw - sqA2);
	const double a0 = aPlus1 - aMinus1 * cw + sqA2;
	const double a1 = 2.0 * (aMinus1 - aPlus1 * cw);
	const double a2 = aPlus1 - aMinus1 * cw - sqA2;

	const double invA0 = 1.0 / a0;
	return NRHFComfortBiquadCoeffs{
		b0 * invA0, b1 * invA0, b2 * invA0,
		a1 * invA0, a2 * invA0
	};
}

inline NRHFComfortBiquadCoeffs NRHFComfortDesignHighShelf(double fc, double fs, double gainDb, double slope)
{
	if (fs <= 0.0 || fc <= 0.0 || fc >= 0.49 * fs || std::abs(gainDb) < 1e-9)
		return NRHFComfortBiquadCoeffs{};
	const double w0 = 2.0 * kNRHFComfortPi * fc / fs;
	return NRHFComfortDesignHighShelfTrig(std::cos(w0), std::sin(w0), gainDb, slope);
}

class NRHFComfortFilter
{
	double sampleRate = 48000.0;
	int channels = 2;
	bool useStage1 = false;
	bool useStage2 = false;
	double cw1 = 1.0, sw1 = 0.0;
	double cw2 = 1.0, sw2 = 0.0;
	double smoothAlpha = 1.0;

	double smoothed = 0.0;
	bool stage2Active = false;
	NRHFComfortBiquadCoeffs c1{};
	NRHFComfortBiquadCoeffs c2{};

	// Transposed Direct Form II states (stereo-capable, double precision).
	double s1_z1[2] = { 0.0, 0.0 };
	double s1_z2[2] = { 0.0, 0.0 };
	double s2_z1[2] = { 0.0, 0.0 };
	double s2_z2[2] = { 0.0, 0.0 };

	void UpdateCoeffs(double c)
	{
		if (useStage1 && c > 0.0)
			c1 = NRHFComfortDesignHighShelfTrig(cw1, sw1, NRHFComfortShelf1Db(c), kNRHFComfortShelf1Slope);
		else
			c1 = NRHFComfortBiquadCoeffs{};

		if (useStage2 && c > kNRHFComfortShelf2Knee)
		{
			c2 = NRHFComfortDesignHighShelfTrig(cw2, sw2, NRHFComfortShelf2Db(c), kNRHFComfortShelf2Slope);
			stage2Active = true;
		}
		else
		{
			c2 = NRHFComfortBiquadCoeffs{};
			stage2Active = false;
		}
	}

	static inline double StepBiquad(double x, const NRHFComfortBiquadCoeffs& c, double& z1, double& z2)
	{
		const double y = c.b0 * x + z1;
		z1 = c.b1 * x - c.a1 * y + z2;
		z2 = c.b2 * x - c.a2 * y;
		return y;
	}

	static inline void FlushDenormal(double& v)
	{
		if (std::abs(v) < 1e-30) v = 0.0;
	}

public:
	explicit NRHFComfortFilter(double rate, int numChannels = 2)
		: sampleRate(rate > 0.0 ? rate : 48000.0)
		, channels(numChannels == 1 ? 1 : 2)
	{
		if (sampleRate > 8000.0)
		{
			useStage1 = true;
			const double fc1 = std::min(kNRHFComfortShelf1Hz, 0.45 * sampleRate);
			const double w1 = 2.0 * kNRHFComfortPi * fc1 / sampleRate;
			cw1 = std::cos(w1);
			sw1 = std::sin(w1);
		}
		if (0.45 * sampleRate >= kNRHFComfortShelf2Hz)
		{
			useStage2 = true;
			const double w2 = 2.0 * kNRHFComfortPi * kNRHFComfortShelf2Hz / sampleRate;
			cw2 = std::cos(w2);
			sw2 = std::sin(w2);
		}
		smoothAlpha = 1.0 - std::exp(-1.0 / (kNRHFComfortSmoothTimeSec * sampleRate));
		Reset();
	}

	void Reset()
	{
		smoothed = 0.0;
		stage2Active = false;
		c1 = NRHFComfortBiquadCoeffs{};
		c2 = NRHFComfortBiquadCoeffs{};
		for (int ch = 0; ch < 2; ++ch)
		{
			s1_z1[ch] = s1_z2[ch] = 0.0;
			s2_z1[ch] = s2_z2[ch] = 0.0;
		}
	}

	// Snap smoothed value without ramp (intended for offline/test steady-state checks).
	void SetImmediate(float comfort)
	{
		smoothed = double(NRHFComfortClamp(comfort));
		UpdateCoeffs(smoothed);
	}

	double GetSmoothed() const { return smoothed; }
	bool HasStage1() const { return useStage1; }
	bool HasStage2() const { return useStage2; }

	void GetCoeffs(NRHFComfortBiquadCoeffs& out1, NRHFComfortBiquadCoeffs& out2) const
	{
		out1 = c1;
		out2 = c2;
	}

	// Process interleaved float32 samples in place.
	// Returns true while active; returns false when target == 0 and smoother has
	// fully settled below kNRHFComfortBypassEps (caller may destroy filter and bypass).
	bool Process(float* interleaved, int frames, float targetComfort)
	{
		const double target = double(NRHFComfortClamp(targetComfort));
		if (target <= 0.0 && smoothed < kNRHFComfortBypassEps)
		{
			Reset();
			return false;
		}
		if (frames <= 0 || !interleaved)
			return true;

		if (std::abs(target - smoothed) <= kNRHFComfortSettleEps)
		{
			if (smoothed != target)
			{
				smoothed = target;
				UpdateCoeffs(smoothed);
			}
			if (smoothed <= 0.0)
			{
				Reset();
				return false;
			}

			if (stage2Active)
			{
				for (int i = 0; i < frames; ++i)
				{
					for (int ch = 0; ch < channels; ++ch)
					{
						const int idx = i * channels + ch;
						double y = StepBiquad(double(interleaved[idx]), c1, s1_z1[ch], s1_z2[ch]);
						y = StepBiquad(y, c2, s2_z1[ch], s2_z2[ch]);
						interleaved[idx] = static_cast<float>(y);
					}
				}
			}
			else if (useStage1)
			{
				for (int i = 0; i < frames; ++i)
				{
					for (int ch = 0; ch < channels; ++ch)
					{
						const int idx = i * channels + ch;
						double y = StepBiquad(double(interleaved[idx]), c1, s1_z1[ch], s1_z2[ch]);
						interleaved[idx] = static_cast<float>(y);
					}
				}
			}
		}
		else
		{
			for (int i = 0; i < frames; ++i)
			{
				smoothed += smoothAlpha * (target - smoothed);
				if (target <= 0.0 && smoothed < kNRHFComfortBypassEps)
					smoothed = 0.0;
				UpdateCoeffs(smoothed);

				for (int ch = 0; ch < channels; ++ch)
				{
					const int idx = i * channels + ch;
					double y = double(interleaved[idx]);
					if (useStage1)
						y = StepBiquad(y, c1, s1_z1[ch], s1_z2[ch]);
					if (useStage2)
						y = StepBiquad(y, c2, s2_z1[ch], s2_z2[ch]);
					interleaved[idx] = static_cast<float>(y);
				}
			}
		}

		for (int ch = 0; ch < channels; ++ch)
		{
			FlushDenormal(s1_z1[ch]);
			FlushDenormal(s1_z2[ch]);
			FlushDenormal(s2_z1[ch]);
			FlushDenormal(s2_z2[ch]);
		}

		if (target <= 0.0 && smoothed < kNRHFComfortBypassEps)
		{
			Reset();
			return false;
		}
		return true;
	}
};
