#pragma once

#include "CoreMinimal.h"
#include "Widgets/SLeafWidget.h"
#include "Rendering/DrawElementTypes.h"
#include "Framework/Application/SlateApplication.h"
#include "Rendering/SlateRenderer.h"
#include "Fonts/FontMeasure.h"
#include "Fonts/CompositeFont.h"
#include "Styling/CoreStyle.h"
#include "Misc/Paths.h"
#include "InputCoreTypes.h"
#include "ImageUtils.h"
#include "Engine/Texture2D.h"

/** Loads a PNG (straight alpha) from the lab folder into a rooted transient texture and a Slate brush. */
inline TSharedPtr<FSlateBrush> LoadLabBrush(const TCHAR* Relative)
{
 const FString Path=FPaths::ProjectDir()/Relative;
 if(!FPaths::FileExists(Path))return nullptr;
 UTexture2D* Texture=FImageUtils::ImportFileAsTexture2D(Path);
 if(!Texture)return nullptr;
 Texture->AddToRoot();
 auto Brush=MakeShared<FSlateBrush>();
 Brush->SetResourceObject(Texture);Brush->ImageSize=FVector2D(Texture->GetSizeX(),Texture->GetSizeY());Brush->DrawAs=ESlateBrushDrawType::Image;
 return Brush;
}

/** The Showtime title and build tag, drawn in 1280x720 reference space under the menu. */
class STitleArt final : public SLeafWidget
{
public:
 SLATE_BEGIN_ARGS(STitleArt){}
  SLATE_ARGUMENT(TFunction<float(FName,float)>,Get)
 SLATE_END_ARGS()
 void Construct(const FArguments& A)
 {
  Get=A._Get;
  Title=LoadLabBrush(TEXT("Resources/Showtime/ui/title.png"));
  FontFace=MakeShared<FCompositeFont>(FName(TEXT("Regular")),FPaths::ProjectDir()/TEXT("Resources/Fonts/CormorantSC-Regular.ttf"),EFontHinting::AutoLight,EFontLoadingPolicy::LazyLoad);
  SetVisibility(EVisibility::HitTestInvisible);
 }
 virtual FVector2D ComputeDesiredSize(float)const override{return FVector2D(1280,720);}
 virtual int32 OnPaint(const FPaintArgs&,const FGeometry& G,const FSlateRect&,FSlateWindowElementList& Out,int32 Layer,const FWidgetStyle&,bool)const override
 {
  if(Title&&Read(TEXT("title_enabled"),0)>.5f){
   const float TW=Read(TEXT("title_width"),551),TH=TW*Title->ImageSize.Y/FMath::Max(1.,Title->ImageSize.X);
   FSlateDrawElement::MakeBox(Out,Layer,G.ToPaintGeometry(FVector2D(TW,TH),FSlateLayoutTransform(FVector2D(Read(TEXT("title_x"),337),Read(TEXT("title_y"),4)))),Title.Get(),ESlateDrawEffect::None,FLinearColor::White);
  }
  if(Read(TEXT("build_tag"),0)>.5f){
   const FSlateFontInfo Font(FontFace,19,FName(TEXT("Regular")));
   const FVector2D Size=FSlateApplication::Get().GetRenderer()->GetFontMeasureService()->Measure(TEXT("C17"),Font);
   FSlateDrawElement::MakeText(Out,Layer+1,G.ToPaintGeometry(Size,FSlateLayoutTransform(FVector2D(1280-24-Size.X,720-14-Size.Y))),FString(TEXT("C17")),Font,ESlateDrawEffect::None,FLinearColor(.86f,.84f,.80f,.9f));
  }
  return Layer+2;
 }
private:
 TFunction<float(FName,float)> Get;
 TSharedPtr<FSlateBrush> Title;
 TSharedPtr<const FCompositeFont> FontFace;
 float Read(FName Key,float Default)const{return Get?Get(Key,Default):Default;}
};

/** Reference-space, resolution-independent main-menu artwork and hit targets. */
class SSceneMenu final : public SLeafWidget
{
public:
 SLATE_BEGIN_ARGS(SSceneMenu){}
  SLATE_ARGUMENT(TFunction<float(FName,float)>,Get)
  SLATE_ARGUMENT(TFunction<void(FName,float)>,Set)
  SLATE_ARGUMENT(TFunction<void(int32)>,Activate)
 SLATE_END_ARGS()

 void Construct(const FArguments& A)
 {
  Get=A._Get;Set=A._Set;Activate=A._Activate;
  Selected=FMath::Clamp(FMath::RoundToInt(Read(TEXT("menu_selected"),0)),0,4);
  for(int32 I=0;I<5;++I)Weights[I]=I==Selected?1.f:0.f;
  FontFace=MakeShared<FCompositeFont>(FName(TEXT("Regular")),FPaths::ProjectDir()/TEXT("Resources/Fonts/CormorantSC-Regular.ttf"),EFontHinting::AutoLight,EFontLoadingPolicy::LazyLoad);
  Shell=LoadLabBrush(TEXT("Resources/Showtime/ui/shell.png"));
  SetCanTick(true);SetClipping(EWidgetClipping::ClipToBounds);
 }
 virtual FVector2D ComputeDesiredSize(float)const override
 {return FVector2D(Width(),Height())*MenuScale();}
 virtual bool SupportsKeyboardFocus()const override{return true;}
 FSlateFontInfo GetFontInfo(float Size)const{return FSlateFontInfo(FontFace,Size,FName(TEXT("Regular")));}
 int32 GetSelected()const{return Selected;}
 void Select(int32 Index)
 {
  Index=FMath::Clamp(Index,0,4);
  if(Selected==Index)return;
  Selected=Index;if(Set)Set(TEXT("menu_selected"),float(Index));
  Invalidate(EInvalidateWidgetReason::Paint);
 }
 float RowCenter(int32 Index)const
 {
  const float H=Height(),Ratio=H/544.f;
  const float Top=FMath::Clamp(Read(TEXT("menu_top"),129)*Ratio,55.f,H-240.f);
  const float Gap=103.f*Ratio,Step=FMath::Max(25.f,Read(TEXT("menu_row_spacing"),66))*Ratio;
  const float Fit=FMath::Min(1.f,(H-44.f-Top)/(Gap+3.f*Step));
  return Top+(Index==0?0:(Gap+(Index-1)*Step)*Fit);
 }
 int32 RowAt(FVector2D Local)const{return DesignRowAt(Local/MenuScale());}
 bool HandleMenuKey(FKey Key)
 {
  if(Key==EKeys::Up||Key==EKeys::Gamepad_DPad_Up){Select((Selected+4)%5);return true;}
  if(Key==EKeys::Down||Key==EKeys::Gamepad_DPad_Down){Select((Selected+1)%5);return true;}
  if(Key==EKeys::Enter||Key==EKeys::Gamepad_FaceButton_Bottom){if(Activate)Activate(Selected);return true;}
  return false;
 }
 virtual void Tick(const FGeometry& G,const double Time,const float Delta)override
 {
  SLeafWidget::Tick(G,Time,Delta);AnimationTime=Time;
  const FVector2D Desired=ComputeDesiredSize(1);
  if(!Desired.Equals(LastDesired,.01)){LastDesired=Desired;Invalidate(EInvalidateWidgetReason::Layout);}
  const int32 Saved=FMath::Clamp(FMath::RoundToInt(Read(TEXT("menu_selected"),Selected)),0,4);
  Selected=Saved;
  for(int32 I=0;I<5;++I)Weights[I]=FMath::FInterpTo(Weights[I],I==Selected?1.f:0.f,Delta,18.f);
  Invalidate(EInvalidateWidgetReason::Paint);
 }
 virtual FReply OnMouseMove(const FGeometry& G,const FPointerEvent& E)override
 {
  const int32 Row=DesignRowAt(ToDesign(G,G.AbsoluteToLocal(E.GetScreenSpacePosition())));
  if(Row>=0)Select(Row);
  return Row>=0?FReply::Handled():FReply::Unhandled();
 }
 virtual FReply OnMouseButtonDown(const FGeometry& G,const FPointerEvent& E)override
 {
  if(E.GetEffectingButton()!=EKeys::LeftMouseButton)return FReply::Unhandled();
  Pressed=DesignRowAt(ToDesign(G,G.AbsoluteToLocal(E.GetScreenSpacePosition())));
  if(Pressed<0)return FReply::Unhandled();Select(Pressed);
  return FReply::Handled().SetUserFocus(SharedThis(this),EFocusCause::Mouse).CaptureMouse(SharedThis(this));
 }
 virtual FReply OnMouseButtonUp(const FGeometry& G,const FPointerEvent& E)override
 {
  if(E.GetEffectingButton()!=EKeys::LeftMouseButton||Pressed<0)return FReply::Unhandled();
  const int32 Row=DesignRowAt(ToDesign(G,G.AbsoluteToLocal(E.GetScreenSpacePosition()))),WasPressed=Pressed;Pressed=-1;
  if(Row==WasPressed&&Activate)Activate(Row);
  return FReply::Handled().ReleaseMouseCapture();
 }
 virtual void OnMouseCaptureLost(const FCaptureLostEvent&)override{Pressed=-1;}
 virtual FReply OnKeyDown(const FGeometry&,const FKeyEvent& E)override
 {return HandleMenuKey(E.GetKey())?FReply::Handled():FReply::Unhandled();}
 virtual FCursorReply OnCursorQuery(const FGeometry& G,const FPointerEvent& E)const override
 {return FCursorReply::Cursor(DesignRowAt(ToDesign(G,G.AbsoluteToLocal(E.GetScreenSpacePosition())))>=0?EMouseCursor::Hand:EMouseCursor::Default);}

 /** Showtime style: no frame; fine gold rules with shells above and below the list, faint side
  hairlines, and a glowing copper frame with stepped Art Deco ends around the selected row. */
 int32 PaintShowtime(const FGeometry& G,FSlateWindowElementList& Out,int32 Layer,const FWidgetStyle& Style)const
 {
  const float W=Width(),H=Height(),S=GeometryScale(G),CX=W*.5f;
  const FGeometry Canvas=G.MakeChild(FVector2D(W,H),FSlateLayoutTransform(S));
  const FSlateBrush* White=FCoreStyle::Get().GetBrush("WhiteBrush");
  const float Lines=FMath::Clamp(Read(TEXT("menu_border_opacity"),1.f),0.f,1.f);
  const float Glow=FMath::Clamp(Read(TEXT("menu_glow"),1.f),0.f,2.f);
  const float Orn=FMath::Clamp(Read(TEXT("menu_ornament_scale"),1.f),.25f,2.f);
  const float Panel=FMath::Clamp(Read(TEXT("menu_panel_opacity"),.66f),0.f,1.f);
  const float Breath=1.f+.08f*FMath::Clamp(Read(TEXT("menu_motion"),.35f),0.f,1.f)*FMath::Sin(AnimationTime*1.3);
  const FLinearColor Gold(1.f,.83f,.62f),Copper(1.f,.42f,.13f),Hot(1.f,.93f,.82f),Ember(1.f,.76f,.5f);
  auto WithA=[](FLinearColor C,float A){C.A=A;return C;};
  auto Box=[&](float X,float Y,float BW,float BH,FLinearColor C,int32 Z){
   FSlateDrawElement::MakeBox(Out,Layer+Z,Canvas.ToPaintGeometry(FVector2D(BW,BH),FSlateLayoutTransform(FVector2D(X,Y))),White,ESlateDrawEffect::None,C);};
  auto Line=[&](const TArray<FVector2f>& P,FLinearColor C,float T,int32 Z){
   FSlateDrawElement::MakeLines(Out,Layer+Z,Canvas.ToPaintGeometry(),TArray<FVector2f>(P),ESlateDrawEffect::None,C,true,T);};
  // Slate: Orient_Vertical varies colour left to right (stops on X), Orient_Horizontal top to bottom (stops on Y).
  auto Gradient=[&](float X,float Y,float GW,float GH,TArray<FSlateGradientStop> Stops,EOrientation O,int32 Z){
   FSlateDrawElement::MakeGradient(Out,Layer+Z,Canvas.ToPaintGeometry(FVector2D(GW,GH),FSlateLayoutTransform(FVector2D(X,Y))),MoveTemp(Stops),O);};
  // A crisp line with a soft halo: wider, fainter strokes underneath the core.
  auto GlowLine=[&](const TArray<FVector2f>& P,FLinearColor Core,FLinearColor Halo,float T,float Strength,int32 Z){
   for(int32 K=3;K>=1;--K)Line(P,WithA(Halo,FMath::Clamp(Strength*.17f/K,0.f,1.f)),T+.5f+K*1.9f,Z);
   Line(P,Core,T,Z+1);};
  // Horizontal hairline that fades out at both ends, with its halo.
  auto Fading=[&](float X0,float X1,float Y,float T,FLinearColor C,float A,int32 Z){
   const float L=X1-X0;
   Gradient(X0,Y-T*.5f,L,T,{FSlateGradientStop(FVector2f(0,0),WithA(C,0)),FSlateGradientStop(FVector2f(L*.14f,0),WithA(C,A)),FSlateGradientStop(FVector2f(L*.86f,0),WithA(C,A)),FSlateGradientStop(FVector2f(L,0),WithA(C,0))},Orient_Vertical,Z);};

  // Dark column behind the list, fading out at the top and bottom, so the
  // lettering reads over the haze. Zero opacity removes it.
  if(Panel>0){
   Gradient(10,0,W-20,H,{FSlateGradientStop(FVector2f(0,0),FLinearColor(0,0,0,0)),FSlateGradientStop(FVector2f(0,H*.16f),FLinearColor(0,0,0,.42f*Panel)),FSlateGradientStop(FVector2f(0,H*.8f),FLinearColor(.006f,0,0,.42f*Panel)),FSlateGradientStop(FVector2f(0,H),FLinearColor(0,0,0,0))},Orient_Horizontal,0);
   for(float X:{26.f,W-27.f})
    Gradient(X,H*.26f,1.2f,H*.52f,{FSlateGradientStop(FVector2f(0,0),WithA(Gold,0)),FSlateGradientStop(FVector2f(0,H*.26f),WithA(Gold,.35f*Lines)),FSlateGradientStop(FVector2f(0,H*.52f),WithA(Gold,0))},Orient_Horizontal,1);
  }

  // Gold rules with a shell at the centre and a bead on each side.
  const float RuleHalf=FMath::Min(CX-14.f,128.f);
  for(const float Y:{21.f,H-32.f}){
   Fading(CX-RuleHalf,CX+RuleHalf,Y,9,Copper,.05f*Glow,2);
   Fading(CX-RuleHalf,CX+RuleHalf,Y,3.5f,Copper,.14f*Glow,2);
   Fading(CX-RuleHalf,CX+RuleHalf,Y,1.3f,Hot,.95f*Lines,3);
   for(const float D:{-1.f,1.f}){
    const float BX=CX+D*31*Orn;
    Box(BX-3,Y-3,6,6,WithA(Copper,.18f*Glow),3);Box(BX-1.4f,Y-1.4f,2.8f,2.8f,WithA(Hot,Lines),4);
   }
   const float SH=31*Orn;
   if(Shell){
    const float SW=SH*Shell->ImageSize.X/FMath::Max(1.,Shell->ImageSize.Y);
    // The shell sits on the rule: its tip just below the line.
    FSlateDrawElement::MakeBox(Out,Layer+5,Canvas.ToPaintGeometry(FVector2D(SW,SH),FSlateLayoutTransform(FVector2D(CX-SW*.5f,Y-SH*.7f))),Shell.Get(),ESlateDrawEffect::None,WithA(FLinearColor::White,Lines));
   }
  }

  // Glowing stepped frame around the selected row, cross-faded as the selection moves.
  const float Half=FMath::Clamp(Read(TEXT("menu_frame_width"),146.f),80.f,CX-4.f),HH=24,St=6;
  for(int32 I=0;I<5;++I){
   const float A=Weights[I]*(Pressed==I?.8f:1.f);
   if(A<.002f)continue;
   const float Y=RowCenter(I)+1,L=CX-Half,R=CX+Half,T=Y-HH,B=Y+HH;
   // Dark glass with a warm floor of light under the diamond.
   Gradient(L+St,T,R-L-2*St,B-T,{FSlateGradientStop(FVector2f(0,0),FLinearColor(0,0,0,.40f*A)),FSlateGradientStop(FVector2f(0,HH*1.2f),FLinearColor(.004f,.0015f,.0005f,.55f*A)),FSlateGradientStop(FVector2f(0,HH*2),FLinearColor(.05f,.014f,.003f,.5f*A))},Orient_Horizontal,6);
   Gradient(CX-Half*.7f,B-10,Half*1.4f,12,{FSlateGradientStop(FVector2f(0,0),WithA(Copper,0)),FSlateGradientStop(FVector2f(Half*.7f,0),WithA(Copper,.22f*Glow*A*Breath)),FSlateGradientStop(FVector2f(Half*1.4f,0),WithA(Copper,0))},Orient_Vertical,6);
   for(int32 J=0;J<6;++J){
    const float SW=Half*(1.5f-.12f*J);
    Gradient(CX-SW*.5f,B-3-J*2.f,SW,2.f,{FSlateGradientStop(FVector2f(0,0),WithA(Copper,0)),FSlateGradientStop(FVector2f(SW*.5f,0),WithA(Copper,.10f*FMath::Exp(-J*.45f)*Glow*A*Breath)),FSlateGradientStop(FVector2f(SW,0),WithA(Copper,0))},Orient_Vertical,6);
   }
   // Outer outline: straight top and bottom, two outward steps at each end.
   const float S1=St*.85f,S2=St*1.7f;
   const TArray<FVector2f> Outer={{L+2*St,T},{R-2*St,T},{R-2*St,T+S1},{R-St,T+S1},{R-St,T+S2},{R,T+S2},{R,B-S2},{R-St,B-S2},{R-St,B-S1},{R-2*St,B-S1},{R-2*St,B},
    {L+2*St,B},{L+2*St,B-S1},{L+St,B-S1},{L+St,B-S2},{L,B-S2},{L,T+S2},{L+St,T+S2},{L+St,T+S1},{L+2*St,T+S1},{L+2*St,T}};
   const float In=5;
   const TArray<FVector2f> Inner={{L+2*St+In,T+In},{R-2*St-In,T+In},{R-2*St-In,B-In},{L+2*St+In,B-In},{L+2*St+In,T+In}};
   GlowLine(Outer,WithA(Ember,A*Lines),Copper,1.2f,1.2f*Glow*A*Breath,7);
   // Warm light the frame throws onto the dark below it, strongest at the centre.
   for(int32 J=0;J<14;++J){
    const float Fall=FMath::Exp(-J*.26f),SW=Half*(1.7f-.07f*J);
    Gradient(CX-SW*.5f,B+1+J*2.f,SW,2.f,{FSlateGradientStop(FVector2f(0,0),WithA(Copper,0)),FSlateGradientStop(FVector2f(SW*.5f,0),WithA(Copper,.22f*Fall*Glow*A*Breath)),FSlateGradientStop(FVector2f(SW,0),WithA(Copper,0))},Orient_Vertical,6);
   }
   GlowLine(Inner,WithA(Ember,.9f*A*Lines),Copper,.8f,.6f*Glow*A*Breath,7);
   // Hot centre of the bottom line and the diamond jewel on it.
   Gradient(CX-60,B-1.5f,120,3,{FSlateGradientStop(FVector2f(0,0),WithA(Hot,0)),FSlateGradientStop(FVector2f(60,0),WithA(Hot,.9f*A)),FSlateGradientStop(FVector2f(120,0),WithA(Hot,0))},Orient_Vertical,9);
   // A small glowing pearl on the bottom edge: a warm halo and nested rings that read as a filled bead.
   auto Ring=[&](float R,FLinearColor C,float T){TArray<FVector2f> P;for(int32 K=0;K<=20;++K){const float An=2*PI*K/20;P.Add(FVector2f(CX+R*FMath::Cos(An),B+R*FMath::Sin(An)));}Line(P,C,T,10);};
   Ring(6.5f,WithA(Copper,.22f*Glow*A),3.f);Ring(4.5f,WithA(Copper,.45f*Glow*A),2.f);
   for(const float Rad:{3.2f,2.2f,1.2f,.4f})Ring(Rad,WithA(Hot,A),1.3f);
  }
  const float Gain=FMath::Clamp(Read(TEXT("menu_text_brightness"),1),.15f,2.f);
  DrawLabels(Canvas,Out,Layer,Style,FLinearColor(.90f*Gain,.88f*Gain,.84f*Gain,1),FLinearColor(1.f*Gain,.9f*Gain,.78f*Gain,1),
   FMath::Clamp(Read(TEXT("menu_select_glow"),1.f),0.f,3.f),FMath::Clamp(Read(TEXT("menu_select_bold"),0.f),0.f,3.f));
  return Layer+13;
 }
 virtual int32 OnPaint(const FPaintArgs&,const FGeometry& G,const FSlateRect&,FSlateWindowElementList& Out,int32 Layer,const FWidgetStyle& Style,bool bEnabled)const override
 {
  if(Read(TEXT("menu_style"),0)>.5f)return PaintShowtime(G,Out,Layer,Style);
  const float W=Width(),H=Height(),S=GeometryScale(G);
  const FGeometry Canvas=G.MakeChild(FVector2D(W,H),FSlateLayoutTransform(S));
  const float Border=FMath::Clamp(Read(TEXT("menu_border_opacity"),1.f),0.f,1.f);
  const float Rule=FMath::Clamp(Read(TEXT("menu_border_width"),1.5f),.4f,3.f);
  const float Red=FMath::Clamp(Read(TEXT("menu_red"),.65f),0.f,1.5f);
  const float Glow=FMath::Clamp(Read(TEXT("menu_glow"),1.f),0.f,2.f);
  const float Pulse=1.f+.045f*FMath::Clamp(Read(TEXT("menu_motion"),.35f),0.f,1.f)*FMath::Sin(AnimationTime*.8);
  const float TextGain=FMath::Clamp(Read(TEXT("menu_text_brightness"),1),.15f,2.f);
  const FLinearColor Ivory(.95f,.84f,.68f,Border);
  const FLinearColor Ruby(.42f*Red,.013f,.008f,Border*.85f);
  const FLinearColor Pale(.82f,.70f,.52f,Border*.9f);
  const FSlateBrush* White=FCoreStyle::Get().GetBrush("WhiteBrush");
  auto Box=[&](float X,float Y,float BW,float BH,FLinearColor Color,int32 Z){
   FSlateDrawElement::MakeBox(Out,Layer+Z,Canvas.ToPaintGeometry(FVector2D(BW,BH),FSlateLayoutTransform(FVector2D(X,Y))),White,ESlateDrawEffect::None,Color);};
  auto Line=[&](TArray<FVector2f> P,FLinearColor Color,float Thickness,int32 Z){
   FSlateDrawElement::MakeLines(Out,Layer+Z,Canvas.ToPaintGeometry(),MoveTemp(P),ESlateDrawEffect::None,Color,true,Thickness);};
  auto Segment=[&](float X1,float Y1,float X2,float Y2,FLinearColor C,float Thickness,int32 Z){Line({FVector2f(X1,Y1),FVector2f(X2,Y2)},C,Thickness,Z);};
  auto Rect=[&](float X,float Y,float RW,float RH,FLinearColor C,float Thickness,int32 Z){
   Line({FVector2f(X,Y),FVector2f(X+RW,Y),FVector2f(X+RW,Y+RH),FVector2f(X,Y+RH),FVector2f(X,Y)},C,Thickness,Z);};
  auto RuleFrame=[&](float Inset,FLinearColor C,float Thickness){
   const float Gap=13;
   Line({FVector2f(W*.5f-Gap,Inset),FVector2f(Inset,Inset),FVector2f(Inset,H-Inset),FVector2f(W*.5f-Gap,H-Inset)},C,Thickness,3);
   Line({FVector2f(W*.5f+Gap,Inset),FVector2f(W-Inset,Inset),FVector2f(W-Inset,H-Inset),FVector2f(W*.5f+Gap,H-Inset)},C,Thickness,3);};
  auto Diamond=[&](float X,float Y,float R,FLinearColor C,float Thickness,int32 Z){Line({FVector2f(X,Y-R),FVector2f(X+R,Y),FVector2f(X,Y+R),FVector2f(X-R,Y),FVector2f(X,Y-R)},C,Thickness,Z);};
  auto Gradient=[&](float X,float Y,float GW,float GH,TArray<FSlateGradientStop> Stops,EOrientation Orientation,int32 Z){
   FSlateDrawElement::MakeGradient(Out,Layer+Z,Canvas.ToPaintGeometry(FVector2D(GW,GH),FSlateLayoutTransform(FVector2D(X,Y))),MoveTemp(Stops),Orientation);};

  // Dark translucent glass permits the actual water and reflections to remain visible.
  const float Opacity=FMath::Clamp(Read(TEXT("menu_panel_opacity"),.66f),0.f,1.f);
  Box(1,1,W-2,H-2,FLinearColor(.012f*Red,.00016f,.00022f,Opacity),0);
  Gradient(2,2,W-4,H-4,{FSlateGradientStop(FVector2f(0,0),FLinearColor(.022f*Red,.0002f,.0003f,.16f*Opacity)),FSlateGradientStop(FVector2f(0,H*.52f),FLinearColor(.001f,.00005f,.0001f,.08f*Opacity)),FSlateGradientStop(FVector2f(0,H-4),FLinearColor(.026f*Red,.0002f,.0004f,.08f*Opacity))},Orient_Vertical,1);
  Rect(.6f,.6f,W-1.2f,H-1.2f,Ruby,Rule,2);
  RuleFrame(8,Ivory,Rule*1.15f);RuleFrame(13,Pale,Rule*.85f);
  RuleFrame(19,FLinearColor(.36f*Red,.039f,.025f,Border*.68f),Rule*.75f);

  const float Ornament=FMath::Clamp(Read(TEXT("menu_ornament_scale"),1.f),.25f,2.f);
  const float Radius=29.f*Ornament;
  for(int32 Corner=0;Corner<4;++Corner){
   const bool Right=(Corner&1)!=0,Bottom=(Corner&2)!=0;
   const float CX=Right?W-8:8,CY=Bottom?H-8:8;
   TArray<FVector2f> Arc;
   for(int32 I=0;I<=24;++I){const float A=HALF_PI*I/24;Arc.Add(FVector2f(CX+(Right?-1:1)*Radius*FMath::Cos(A),CY+(Bottom?-1:1)*Radius*FMath::Sin(A)));}
   Line(MoveTemp(Arc),Ivory,Rule*.95f,4);
  }
  for(float Y:{12.f,H-12.f}){
   Diamond(W*.5f,Y,9.f*Ornament,Ivory,Rule*1.1f,5);
   Diamond(W*.5f,Y,4.4f*Ornament,Pale,Rule*.85f,5);
   Box(W*.5f-.8f,Y-.8f,1.6f,1.6f,FLinearColor(.98f,.88f,.68f,Border),5);
  }

  for(int32 I=0;I<5;++I){
   const float Weight=Weights[I],Y=RowCenter(I),Left=32,Right=W-32,BW=Right-Left;
   if(Weight>.002f){
    const float A=Weight*(Pressed==I?.82f:1.f);
    Gradient(Left,Y-33,BW,70,{FSlateGradientStop(FVector2f(0,0),FLinearColor(.22f*Red,.0018f,.003f,.28f*A)),FSlateGradientStop(FVector2f(0,35),FLinearColor(.055f*Red,.0003f,.001f,.35f*A)),FSlateGradientStop(FVector2f(0,70),FLinearColor(.17f*Red,.0007f,.001f,.30f*A))},Orient_Vertical,6);
    Rect(Left,Y-33,BW,70,FLinearColor(.48f*Red,.026f,.014f,.75f*A),Rule*.8f,7);
    // A bright lower hairline, not a broad blurry button. Its glow is drawn
    // separately so reducing Glow preserves the crisp source and diamond.
    const float LY=Y+34,Half=FMath::Min(120.f,BW*.37f),Gap=11.f;
    for(int32 J=-7;J<=7;++J){
     const float Alpha=.25f*FMath::Exp(-float(J*J)/12.f)*Glow*Pulse*A;
     Gradient(W*.5f-Half-7,LY+J,Half*2+14,1,{FSlateGradientStop(FVector2f(0,0),FLinearColor(.95f,.16f,.04f,0)),FSlateGradientStop(FVector2f(16,0),FLinearColor(.95f,.16f,.04f,Alpha)),FSlateGradientStop(FVector2f(Half*2-2,0),FLinearColor(.95f,.16f,.04f,Alpha)),FSlateGradientStop(FVector2f(Half*2+14,0),FLinearColor(.95f,.16f,.04f,0))},Orient_Horizontal,8);
    }
    const FLinearColor Core(.99f,.87f,.72f,A);
    Segment(W*.5f-Half,LY,W*.5f-Gap,LY,Core,2.f,9);
    Segment(W*.5f+Gap,LY,W*.5f+Half,LY,Core,2.f,9);
    Diamond(W*.5f,LY,6.5f*Ornament,Core,1.4f,10);
    Diamond(W*.5f,LY,2.7f*Ornament,Core,.8f,10);
    for(float X:{W*.5f-Half,W*.5f+Half})Box(X-1,LY-1,2,2,FLinearColor(1,.91f,.70f,A),10);
   }
  }
  DrawLabels(Canvas,Out,Layer,Style,FLinearColor(.85f*TextGain,.80f*TextGain,.69f*TextGain,1),FLinearColor(.98f*TextGain,.90f*TextGain,.76f*TextGain,1));
  return Layer+13;
 }
 /** Row labels in Cormorant small caps with explicit tracking; colour blends from Low to High with selection. */
 void DrawLabels(const FGeometry& Canvas,FSlateWindowElementList& Out,int32 Layer,const FWidgetStyle& Style,FLinearColor Low,FLinearColor High,float Glow=0.f,float Bold=0.f)const
 {
  const float W=Width();
  const auto Measure=FSlateApplication::Get().GetRenderer()->GetFontMeasureService();
  static const TCHAR* Labels[]={TEXT("Continue"),TEXT("New Game"),TEXT("Load Game"),TEXT("Settings"),TEXT("Quit")};
  for(int32 I=0;I<5;++I){
   const float Weight=Weights[I],Y=RowCenter(I);
   const float PixelSize=FMath::Clamp(Read(TEXT("menu_font_size"),34.f),16.f,54.f);
   const float SelectedScale=FMath::Clamp(Read(TEXT("menu_selected_scale"),1.25f),1.f,1.6f);
   FSlateFontInfo Font=GetFontInfo(PixelSize*.75f*FMath::Lerp(1.f,SelectedScale,Weight));
   Font.LetterSpacing=0;
   float Tracking=FMath::Clamp(Read(TEXT("menu_tracking"),3.f),0.f,8.f);
   const FString Label(Labels[I]);
   FVector2D Measured=Measure->Measure(Label,Font);
   const float TextFit=FMath::Min(1.f,(W-84.f)/FMath::Max(1.f,float(Measured.X)+(Label.Len()-1)*Tracking));
   if(TextFit<1){Font.Size*=TextFit;Tracking*=TextFit;Measured=Measure->Measure(Label,Font);}
   const FVector2D Size(Measured.X+(Label.Len()-1)*Tracking,Measured.Y);
   const FVector2D Position(W*.5f-Size.X*.5f,Y-Size.Y*.5f-1.f+(Pressed==I?1.f:0.f));
   const FLinearColor TextColor=FMath::Lerp(Low,High,Weight);
   // Draw tracked glyphs explicitly: the simple MakeText path does not apply
   // FSlateFontInfo::LetterSpacing consistently. Keep both measurement and
   // placement in reference pixels so the live spacing control is predictable.
   for(int32 GlyphIndex=0;GlyphIndex<Label.Len();++GlyphIndex){
    const FString Glyph=Label.Mid(GlyphIndex,1);
    const FVector2D GlyphSize=Measure->Measure(Glyph,Font);
    const FVector2D PrefixSize=Measure->Measure(Label.Left(GlyphIndex),Font);
    const FVector2D GlyphPosition=Position+FVector2D(PrefixSize.X+GlyphIndex*Tracking,0);
    FSlateDrawElement::MakeText(Out,Layer+11,Canvas.ToPaintGeometry(GlyphSize,FSlateLayoutTransform(GlyphPosition+FVector2D(0,1))),Glyph,Font,ESlateDrawEffect::None,FLinearColor(0,0,0,.65f*(1.f-Weight)));
    // Selected row: an orange glow around each letter (outline-only passes, widest and faintest first).
    // It starts a few pixels out and the drop shadow fades away, so the letters keep their thin strokes.
    // Slate converts this colour to sRGB: (1,.42,.14) shows as orange, about (255,174,105).
    if(Glow>0&&Weight>.01f){
     // Seven 1-2 px steps, so the glow fades smoothly instead of showing rings.
     for(const int32 Px:{10,8,6,5,4,3,2}){
      const float Alpha=Px>=10?.03f:Px>=8?.04f:Px>=6?.05f:Px>=5?.06f:Px>=4?.07f:.08f;
      FSlateFontInfo Halo=Font;Halo.OutlineSettings.OutlineSize=Px;Halo.OutlineSettings.OutlineColor=FLinearColor(1.f,.42f,.14f,FMath::Clamp(Glow*Weight*Alpha,0.f,1.f));
      // MakeText culls a fully transparent tint (outline included), so the fill gets a trace of alpha.
      // The outline glyph grows by Px on each side but is placed at the fill's origin; shift it back to centre it.
      FSlateDrawElement::MakeText(Out,Layer+11,Canvas.ToPaintGeometry(GlyphSize,FSlateLayoutTransform(GlyphPosition-FVector2D(Px,Px))),Glyph,Halo,ESlateDrawEffect::None,FLinearColor(1,1,1,.002f));
     }
    }
    FSlateFontInfo Face=Font;
    // Optional heavier letters: a 1 px outline in the letter colour at partial strength (Bold 1 = 45%).
    if(Bold>0&&Weight>.5f){Face.OutlineSettings.OutlineSize=1;Face.OutlineSettings.OutlineColor=FLinearColor(TextColor.R,TextColor.G,TextColor.B,FMath::Clamp(.45f*Bold,0.f,1.f));}
    FSlateDrawElement::MakeText(Out,Layer+12,Canvas.ToPaintGeometry(GlyphSize,FSlateLayoutTransform(GlyphPosition)),Glyph,Face,ESlateDrawEffect::None,TextColor*Style.GetColorAndOpacityTint());
   }
  }
 }
private:
 TFunction<float(FName,float)> Get;
 TFunction<void(FName,float)> Set;
 TFunction<void(int32)> Activate;
 TSharedPtr<const FCompositeFont> FontFace;
 TSharedPtr<FSlateBrush> Shell;
 int32 Selected=0,Pressed=-1;
 float Weights[5]={1,0,0,0,0};
 double AnimationTime=0;
 FVector2D LastDesired=FVector2D::ZeroVector;
 float Read(FName Key,float Default)const{return Get?Get(Key,Default):Default;}
 float Width()const{return FMath::Clamp(Read(TEXT("menu_width"),400.f),260.f,650.f);}
 float Height()const{return FMath::Clamp(Read(TEXT("menu_height"),544.f),400.f,680.f);}
 float MenuScale()const{return FMath::Min(FMath::Clamp(Read(TEXT("menu_scale"),1.f),.6f,1.3f),720.f/Height());}
 float GeometryScale(const FGeometry& G)const{return FMath::Max(.001f,FMath::Min(float(G.GetLocalSize().X/Width()),float(G.GetLocalSize().Y/Height())));}
 FVector2D ToDesign(const FGeometry& G,FVector2D Local)const{return Local/GeometryScale(G);}
 int32 DesignRowAt(FVector2D P)const
 {
  if(P.X<30||P.X>Width()-30||P.Y<20||P.Y>Height()-20)return -1;
  const float HalfHit=FMath::Min(32.f,(RowCenter(4)-RowCenter(3))*.48f);
  for(int32 I=0;I<5;++I)if(FMath::Abs(P.Y-RowCenter(I))<HalfHit)return I;
  return -1;
 }
};
