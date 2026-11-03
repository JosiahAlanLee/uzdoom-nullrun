// SPDX-License-Identifier: GPL-3.0-or-later
#include "simtexture.h"
#include "vm.h"
#include "r_defs.h"
#include "g_levellocals.h"
#include "texturemanager.h"
#include "c_cvars.h"
#include <cmath>
#include <algorithm>

EXTERN_CVAR(Int, topskew)
EXTERN_CVAR(Int, midskew)
EXTERN_CVAR(Int, bottomskew)
DEFINE_ACTION_FUNCTION(_SimTexture, Seed)
{
    PARAM_PROLOGUE; PARAM_STRING(name); PARAM_FLOAT(seedU); PARAM_FLOAT(seedV);
    PARAM_FLOAT(radius); PARAM_INT(channel); PARAM_FLOAT(amount);
    const bool success=SimTextures::AddSeed(name,seedU,seedV,radius,channel,amount);
    ACTION_RETURN_BOOL(success);
}
DEFINE_ACTION_FUNCTION(_SimTexture, SetParam)
{
    PARAM_PROLOGUE; PARAM_STRING(name); PARAM_STRING(parameterName); PARAM_FLOAT(value);
    ACTION_RETURN_BOOL(SimTextures::SetParam(name,parameterName,value));
}
DEFINE_ACTION_FUNCTION(_SimTexture, Pause)
{
    PARAM_PROLOGUE; PARAM_STRING(name); PARAM_BOOL(paused);
    ACTION_RETURN_BOOL(SimTextures::Pause(name,paused));
}

// Same FTexCoordInfo scaling/offset convention and plane reference heights as
// HWWall::DoTexture/DoMidTexture. Coordinates remain unwrapped until the caller
// seeds them, making diagnostics useful for repeated textures.
static bool WallUV(line_t* line,int side,DVector3 hit,int part,DVector2& uv)
{
    if(!line || side<0 || side>1 || !line->sidedef[side] || !std::isfinite(hit.X) || !std::isfinite(hit.Y) || !std::isfinite(hit.Z)) return false;
    auto sd=line->sidedef[side]; auto front=sd->sector;
    auto back=line->sidedef[1-side]?line->sidedef[1-side]->sector:nullptr;
    if(!(line->flags&(ML_TWOSIDED|ML_3DMIDTEX))) back=nullptr;
    if(line->isVisualPortal() || front->GetHeightSec() || (back && back->GetHeightSec())) return false;
    if(part<0)
    {
        part=side_t::mid;
        if(back && hit.Z>back->ceilingplane.ZatPoint(hit)) part=side_t::top;
        else if(back && hit.Z<back->floorplane.ZatPoint(hit)) part=side_t::bottom;
    }
    if(part<0 || part>2 || (!back && part!=side_t::mid)) return false;
    auto texture=TexMan.GetGameTexture(sd->GetTexture(part),true);
    if(!texture || !texture->isValid()) return false;
    const double sx=sd->GetTextureXScale(part), sy=sd->GetTextureYScale(part);
    if(!std::isfinite(sx) || !std::isfinite(sy) || std::abs(sx)<1e-6 || std::abs(sy)<1e-6 || std::abs(sx)>1e6 || std::abs(sy)>1e6) return false;
    FTexCoordInfo tci;
    tci.GetFromTexture(texture,float(sx),float(sy),!!(sd->GetLevel()->flags3&LEVEL3_FORCEWORLDPANNING));
    if(!tci.mRenderWidth || !tci.mRenderHeight) return false;
    auto a=side?line->v2:line->v1; auto b=side?line->v1:line->v2;
    double dx=b->fX()-a->fX(),dy=b->fY()-a->fY(),len2=dx*dx+dy*dy;
    if(len2<=0) return false;
    double fraction=((hit.X-a->fX())*dx+(hit.Y-a->fY())*dy)/len2;
    fraction=std::clamp(fraction,0.,1.);
    double fc=front->GetPlaneTexZ(sector_t::ceiling),ff=front->GetPlaneTexZ(sector_t::floor);
    double anchor=fc;
    if(part==side_t::mid && back)
    {
        double bc=back->GetPlaneTexZ(sector_t::ceiling),bf=back->GetPlaneTexZ(sector_t::floor);
        anchor=(line->flags&ML_DONTPEGBOTTOM)?std::max(ff,bf)+std::abs(tci.mRenderHeight):std::min(fc,bc);
    }
    else if(part==side_t::mid)
    {
        if(line->flags&ML_DONTPEGBOTTOM) anchor=ff+tci.mRenderHeight;
    }
    else if(part==side_t::top)
    {
        if(!(line->flags&ML_DONTPEGTOP)) anchor=back->GetPlaneTexZ(sector_t::ceiling)+tci.mRenderHeight;
    }
    else
    {
        anchor=back->GetPlaneTexZ(sector_t::floor);
        if(line->flags&ML_DONTPEGBOTTOM) anchor=fc+tci.mRenderHeight;
    }
    int skew=sd->textures[part].skew;
    if(!skew) skew=part==side_t::top?int(topskew):part==side_t::bottom?int(bottomskew):int(midskew);
    sector_t* skewSector=nullptr;int plane=sector_t::ceiling;
    if(skew==side_t::skew_front_ceiling) skewSector=front;
    if(skew==side_t::skew_front_floor){skewSector=front;plane=sector_t::floor;}
    if(skew==side_t::skew_back_ceiling) skewSector=back;
    if(skew==side_t::skew_back_floor){skewSector=back;plane=sector_t::floor;}
    if(skewSector)
    {
        auto& p=plane==sector_t::floor?skewSector->floorplane:skewSector->ceilingplane;
        anchor+=fraction*(p.ZatPoint(b)-p.ZatPoint(a));
    }
    double height=tci.mRenderHeight;
    if(part==side_t::mid && back && height<0) height=-height;
    uv.X=(tci.TextureOffset(float(sd->GetTextureXOffset(part)))+sd->TexelLength*fraction)/tci.mRenderWidth;
    uv.Y=(anchor+tci.RowOffset(float(sd->GetTextureYOffset(part)))-hit.Z)/height;
    if(part==side_t::mid && back && tci.mRenderHeight<0) uv.Y=1-uv.Y;
    return true;
}
DEFINE_ACTION_FUNCTION(_SimTexture, WallUV)
{
    PARAM_PROLOGUE;PARAM_POINTER(line,line_t);PARAM_INT(side);
    PARAM_FLOAT(x);PARAM_FLOAT(y);PARAM_FLOAT(z);PARAM_INT(part);
    DVector2 uv(0,0);bool ok=WallUV(line,side,DVector3(x,y,z),part,uv);
    if(numret>0) ret[0].SetInt(ok);
    if(numret>1) ret[1].SetVector2(uv);
    return std::min(numret,2);
}

// Match hw_SetPlaneTextureRotation: S1 * T * S2 * R applied to
// (world X / 64, -world Y / 64), then wrap to the requested texture tile.
static bool FlatUV(sector_t* sec, int plane, DVector3 pos, DVector2& uv)
{
    if (!sec || (plane != sector_t::floor && plane != sector_t::ceiling) ||
        !std::isfinite(pos.X) || !std::isfinite(pos.Y) || !std::isfinite(pos.Z)) return false;
    auto texture = TexMan.GetGameTexture(sec->GetTexture(plane), true);
    if (!texture || !texture->isValid()) return false;
    const double w = texture->GetDisplayWidth(), h = texture->GetDisplayHeight();
    if (!(w > 0) || !(h > 0)) return false;
    // HWSectorPlane stores these values as floats before building the matrix.
    const float sx = sec->GetXScale(plane), sy = sec->GetYScale(plane);
    const float ox = sec->GetXOffset(plane), oy = sec->GetYOffset(plane);
    const float angle = sec->GetAngle(plane).Degrees();
    if (!std::isfinite(sx) || !std::isfinite(sy) || !std::isfinite(ox) ||
        !std::isfinite(oy) || !std::isfinite(angle)) return false;
    const DAngle rotation = DAngle::fromDeg(-angle);
    const double c = rotation.Cos(), s = rotation.Sin();
    uv.X = sx * ((pos.X * c + pos.Y * s + ox) / w);
    uv.Y = (texture->isHardwareCanvas() ? -sy : sy) *
        ((pos.X * s - pos.Y * c + oy) / h);
    if (!std::isfinite(uv.X) || !std::isfinite(uv.Y)) return false;
    uv.X -= std::floor(uv.X);
    uv.Y -= std::floor(uv.Y);
    return true;
}
DEFINE_ACTION_FUNCTION(_SimTexture, FlatUV)
{
    PARAM_PROLOGUE; PARAM_POINTER(sec, sector_t); PARAM_INT(plane);
    PARAM_FLOAT(x); PARAM_FLOAT(y); PARAM_FLOAT(z);
    DVector2 uv(0, 0);
    const bool ok = FlatUV(sec, plane, DVector3(x, y, z), uv);
    if (!ok) uv = DVector2(0, 0);
    if (numret > 0) ret[0].SetInt(ok);
    if (numret > 1) ret[1].SetVector2(uv);
    return std::min(numret, 2);
}
