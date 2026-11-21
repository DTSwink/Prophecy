#pragma once

#include "CoreMinimal.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "Framework/Application/SlateApplication.h"
#include "Styling/CoreStyle.h"
#include "Styling/SlateTypes.h"
#include "Widgets/SCompoundWidget.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SSlider.h"
#include "Widgets/Input/SNumericEntryBox.h"
#include "Widgets/Input/SCheckBox.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/Text/STextBlock.h"

struct FSceneControlsCallbacks
{
 TFunction<float(FName, float)> Get;
 TFunction<void(FName, float)> Set;
 TFunction<void()> Save;
 TFunction<void()> Revert;
 TFunction<void()> ResetPosition;
 TFunction<void()> ClearWaves;
 TFunction<FText()> StatusText;
 TFunction<void()> ToggleBodyView;
 TFunction<bool()> BodyView;
 int32 InitialTab=1;
};

/** Live scene controls. The owner handles Tab visibility and persistence. */
class SSceneControls final : public SCompoundWidget
{
public:
 SLATE_BEGIN_ARGS(SSceneControls) {}
  SLATE_ARGUMENT(FSceneControlsCallbacks, Callbacks)
 SLATE_END_ARGS()

 void SetActiveTab(int32 Index){ActiveTab=FMath::Clamp(Index,0,7);Invalidate(EInvalidateWidgetReason::Layout);}
 int32 GetActiveTab() const{return ActiveTab;}

 void Construct(const FArguments& Args)
 {
  Callbacks = Args._Callbacks;
  ActiveTab=Callbacks.InitialTab;
  PanelBrush = FSlateRoundedBoxBrush(
   FLinearColor(.017f, .020f, .026f, .96f), 9.f,
   FLinearColor(.24f, .18f, .16f, .9f), 1.f);
  SliderStyle = FCoreStyle::Get().GetWidgetStyle<FSliderStyle>("Slider");
  SliderStyle.SetBarThickness(3.f)
   .SetNormalBarImage(FSlateRoundedBoxBrush(FLinearColor::White, 1.5f))
   .SetHoveredBarImage(FSlateRoundedBoxBrush(FLinearColor::White, 1.5f))
   .SetNormalThumbImage(FSlateRoundedBoxBrush(FLinearColor::White, 5.f, FVector2f(10.f, 10.f)))
   .SetHoveredThumbImage(FSlateRoundedBoxBrush(FLinearColor::White, 5.f, FVector2f(10.f, 10.f)));
  ButtonStyle = FCoreStyle::Get().GetWidgetStyle<FButtonStyle>("Button");
  ButtonStyle.SetNormal(FSlateRoundedBoxBrush(FLinearColor(.055f, .059f, .068f, 1.f), 4.f))
   .SetHovered(FSlateRoundedBoxBrush(FLinearColor(.095f, .102f, .117f, 1.f), 4.f))
   .SetPressed(FSlateRoundedBoxBrush(FLinearColor(.035f, .038f, .045f, 1.f), 4.f))
   .SetNormalPadding(FMargin(8.f, 6.f)).SetPressedPadding(FMargin(8.f, 6.f));
  SaveStyle = ButtonStyle;
  SaveStyle.SetNormal(FSlateRoundedBoxBrush(FLinearColor(.28f, .035f, .045f, 1.f), 4.f))
   .SetHovered(FSlateRoundedBoxBrush(FLinearColor(.42f, .052f, .065f, 1.f), 4.f))
   .SetPressed(FSlateRoundedBoxBrush(FLinearColor(.18f, .023f, .03f, 1.f), 4.f));

  auto Rows = SNew(SVerticalBox);
  // Tabs: 0 Camera, 1 Lights, 2 Smoke, 3 Floor, 4 Body, 5 Menu, 6 Image, 7 Weather.
  auto Camera = SNew(SVerticalBox).Visibility_Lambda([this](){return ActiveTab==0?EVisibility::Visible:EVisibility::Collapsed;});
  auto Lights = SNew(SVerticalBox).Visibility_Lambda([this](){return ActiveTab==1?EVisibility::Visible:EVisibility::Collapsed;});
  auto Smoke = SNew(SVerticalBox).Visibility_Lambda([this](){return ActiveTab==2?EVisibility::Visible:EVisibility::Collapsed;});
  auto Ground = SNew(SVerticalBox).Visibility_Lambda([this](){return ActiveTab==3?EVisibility::Visible:EVisibility::Collapsed;});
  auto Water = SNew(SVerticalBox).Visibility_Lambda([this](){return ActiveTab==3?EVisibility::Visible:EVisibility::Collapsed;});
  auto Wet = SNew(SVerticalBox).Visibility_Lambda([this](){return ActiveTab==4?EVisibility::Visible:EVisibility::Collapsed;});
  auto BodyLook = SNew(SVerticalBox).Visibility_Lambda([this](){return ActiveTab==4?EVisibility::Visible:EVisibility::Collapsed;});
  auto Menu = SNew(SVerticalBox).Visibility_Lambda([this](){return ActiveTab==5?EVisibility::Visible:EVisibility::Collapsed;});
  auto Image = SNew(SVerticalBox).Visibility_Lambda([this](){return ActiveTab==6?EVisibility::Visible:EVisibility::Collapsed;});
  auto Rain = SNew(SVerticalBox).Visibility_Lambda([this](){return ActiveTab==7?EVisibility::Visible:EVisibility::Collapsed;});
  auto Air = SNew(SVerticalBox).Visibility_Lambda([this](){return ActiveTab==7?EVisibility::Visible:EVisibility::Collapsed;});
  for(const auto& Box:{Camera,Lights,Smoke,Ground,Water,Wet,BodyLook,Menu,Image,Rain,Air})Rows->AddSlot().AutoHeight()[Box];
  auto AllRows=Rows;Rows=Ground;
  AddSection(Rows, TEXT("GROUND"), TEXT("Scale, shape and dark areas"));
  AddSlider(Rows, TEXT("ground_scale"), TEXT("Pattern size"), .4f, 3.f, 1.f, EValueFormat::Multiplier,
   TEXT("Change the size of the ground forms without changing the camera."));
  AddSlider(Rows, TEXT("ground_shape"), TEXT("Broad forms"), 0.f, 1.f, 1.f, EValueFormat::Percent,
   TEXT("Blend from the earlier fine grain to the broader flowing forms in the reference."));
  AddSlider(Rows, TEXT("ground_darkness"), TEXT("Dark areas"), 0.f, 1.f, 1.f, EValueFormat::Percent,
   TEXT("Keep the deeper black areas at 100%, or lift them toward dark crimson."));
  AddSlider(Rows, TEXT("ground_contrast"), TEXT("Contrast"), .5f, 2.f, 1.f, EValueFormat::Multiplier,
   TEXT("Adjust the separation between the crimson and darker forms."));

  AddSlider(Rows, TEXT("wind_strength"), TEXT("Background ripple"), 0.f, 1.f, .16f, EValueFormat::Percent,
   TEXT("Ambient water movement. Zero removes it; rain and mannequin contact remain independent."));

  AddSection(Rows,TEXT("REFLECTION LIGHTS"),TEXT("Move all seven cards"));
  Rows->AddSlot().AutoHeight().Padding(0,3,4,5)
  [SNew(SHorizontalBox)
   + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)
   [SNew(STextBlock).Text(FText::FromString(TEXT("Card depth (m)"))).Font(FCoreStyle::GetDefaultFontStyle("Regular",10)).ColorAndOpacity(Ivory)]
   + SHorizontalBox::Slot().AutoWidth()
   [SNew(SBox).WidthOverride(90)
    [SNew(SNumericEntryBox<float>).AllowSpin(false).MinValue(-200.f).MaxValue(200.f)
     .MinFractionalDigits(0).MaxFractionalDigits(2)
     .Value_Lambda([this]()->TOptional<float>{return Read(TEXT("reflection_card_depth"),80);})
     .OnValueCommitted_Lambda([this](float V,ETextCommit::Type Why){if(Callbacks.Set)Callbacks.Set(TEXT("reflection_card_depth"),V);if(Why==ETextCommit::OnEnter)RestoreViewportFocus();})
     .ToolTipText(FText::FromString(TEXT("Depth in metres: 80 is the original position. Negative values move the reflection cards toward and past the camera. Enter or leave the field to apply.")))]]];
  Rows->AddSlot().AutoHeight().Padding(0,0,4,5)
  [SNew(SSlider).Style(&SliderStyle).IsFocusable(false).IndentHandle(false)
   .SliderBarColor(FLinearColor(.18f,.115f,.12f,1)).SliderHandleColor(FLinearColor(.8f,.69f,.56f,1))
   .Value_Lambda([this](){return (FMath::Clamp(Read(TEXT("reflection_card_depth"),80),-200.f,200.f)+200.f)/400.f;})
   .OnValueChanged_Lambda([this](float V){if(Callbacks.Set)Callbacks.Set(TEXT("reflection_card_depth"),FMath::Lerp(-200.f,200.f,V));})
   .OnMouseCaptureEnd_Lambda([](){RestoreViewportFocus();})];
  Rows->AddSlot().AutoHeight()
  [SNew(STextBlock).Text(FText::FromString(TEXT("-200 to 200 m. Positive: behind mannequin.\nNegative: toward camera. Original: 80 m."))).Font(FCoreStyle::GetDefaultFontStyle("Regular",9)).ColorAndOpacity(Muted)];

  Rows->AddSlot().AutoHeight().Padding(0,9,4,5)
  [SNew(SHorizontalBox)
   + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)
   [SNew(STextBlock).Text(FText::FromString(TEXT("Card width (x)"))).Font(FCoreStyle::GetDefaultFontStyle("Regular",10)).ColorAndOpacity(Ivory)]
   + SHorizontalBox::Slot().AutoWidth()
   [SNew(SBox).WidthOverride(90)
    [SNew(SNumericEntryBox<float>).AllowSpin(false).MinValue(.1f).MaxValue(4.f)
     .MinFractionalDigits(1).MaxFractionalDigits(2)
     .Value_Lambda([this]()->TOptional<float>{return Read(TEXT("reflection_card_width"),1);})
     .OnValueCommitted_Lambda([this](float V,ETextCommit::Type Why){if(Callbacks.Set)Callbacks.Set(TEXT("reflection_card_width"),V);if(Why==ETextCommit::OnEnter)RestoreViewportFocus();})
     .ToolTipText(FText::FromString(TEXT("Width multiplier for all seven reflection cards. 1x preserves their original 1.8, 2.2 and 2.6 metre widths; height and brightness stay unchanged. Enter or leave the field to apply.")))]]];
  Rows->AddSlot().AutoHeight().Padding(0,0,4,5)
  [SNew(SSlider).Style(&SliderStyle).IsFocusable(false).IndentHandle(false)
   .SliderBarColor(FLinearColor(.18f,.115f,.12f,1)).SliderHandleColor(FLinearColor(.8f,.69f,.56f,1))
   .Value_Lambda([this](){return (FMath::Clamp(Read(TEXT("reflection_card_width"),1),.1f,4.f)-.1f)/3.9f;})
   .OnValueChanged_Lambda([this](float V){if(Callbacks.Set)Callbacks.Set(TEXT("reflection_card_width"),FMath::Lerp(.1f,4.f,V));})
   .OnMouseCaptureEnd_Lambda([](){RestoreViewportFocus();})];

  Rows=Rain;
  AddSection(Rows, TEXT("RAIN"), TEXT("Fine drops, gusts and surface impacts"));
  Rows->AddSlot().AutoHeight().Padding(0.f,3.f,0.f,8.f)
  [SNew(SButton).ButtonStyle(&ButtonStyle).IsFocusable(false).HAlign(HAlign_Center)
   .OnClicked_Lambda([this](){if(Callbacks.Set){Callbacks.Set(TEXT("rain_amount"),3.8f);Callbacks.Set(TEXT("rain_width"),.07f);Callbacks.Set(TEXT("rain_length"),16.f);Callbacks.Set(TEXT("rain_brightness"),1.4f);Callbacks.Set(TEXT("rain_gust"),.35f);Callbacks.Set(TEXT("rain_slant"),.65f);Callbacks.Set(TEXT("fog_amount"),.55f);Callbacks.Set(TEXT("haze_amount"),.5f);}RestoreViewportFocus();return FReply::Handled();})
   [SNew(STextBlock).Text(FText::FromString(TEXT("Try fine storm"))).Font(FCoreStyle::GetDefaultFontStyle("Bold",10)).ColorAndOpacity(Ivory)]];
  AddSlider(Rows, TEXT("rain_amount"), TEXT("Density"), 0.f, 4.f, .35f, EValueFormat::RainPercent,
   TEXT("Four times the previous maximum. Old 80% is now 20%; 100% is a dense downpour. Zero turns rain off."));
  AddSlider(Rows, TEXT("rain_width"), TEXT("Drop width"), .025f, .6f, .12f, EValueFormat::Millimetres,
   TEXT("Use a narrow width and high density for fine rain."));
  AddSlider(Rows, TEXT("rain_length"), TEXT("Streak length"), 2.f, 40.f, 18.f, EValueFormat::Centimetres,
   TEXT("Length of the visible rain streaks."));
  AddSlider(Rows, TEXT("rain_brightness"), TEXT("Brightness"), .25f, 6.f, 2.4f, EValueFormat::Multiplier,
   TEXT("Control how strongly the drops catch the light."));
  AddSlider(Rows, TEXT("rain_gust"), TEXT("Turbulence"), 0.f, 2.f, .65f, EValueFormat::Multiplier,
   TEXT("Moving gusts bend and vary the rain through its height."));
  AddSlider(Rows, TEXT("rain_speed"), TEXT("Fall speed"), .3f, 2.f, 1.f, EValueFormat::Multiplier,
   TEXT("Change how quickly the visible drops fall."));
  AddSlider(Rows, TEXT("rain_slant"), TEXT("Slant"), -1.f, 1.f, .08f, EValueFormat::Percent,
   TEXT("Negative leans left; zero falls straight; positive leans right."));
  AddSlider(Rows, TEXT("rain_ripple_strength"), TEXT("Surface impact"), 0.f, 1.f, .35f, EValueFormat::Percent,
   TEXT("Adjust rain ripples independently from mannequin contact."));
  AddSlider(Rows, TEXT("rain_ripple_size"), TEXT("Ripple size"), .4f, 2.f, 1.f, EValueFormat::Multiplier,
   TEXT("Change the size of the small rings made by rain."));

  Rows=Air;
  AddSection(Rows, TEXT("UPPER SMOKE BANK"), TEXT("Rolling bank with a clear center (rain look)"));
  Rows->AddSlot().AutoHeight().Padding(0.f,3.f,0.f,8.f)
  [SNew(SButton).ButtonStyle(&ButtonStyle).IsFocusable(false).HAlign(HAlign_Center)
   .ToolTipText(FText::FromString(TEXT("Gather the smoke above the scene and turn off middle mist. Save look keeps these settings.")))
   .OnClicked_Lambda([this](){
    if(Callbacks.Set){
     Callbacks.Set(TEXT("fog_amount"),0.f);
     Callbacks.Set(TEXT("haze_amount"),.65f);
     Callbacks.Set(TEXT("haze_height"),350.f);
     Callbacks.Set(TEXT("haze_spread"),1.f);
     Callbacks.Set(TEXT("smoke_horizontal_width"),1.f);
     Callbacks.Set(TEXT("haze_speed"),.12f);
     Callbacks.Set(TEXT("smoke_roll"),.65f);
     Callbacks.Set(TEXT("smoke_lower_edge"),.28f);
     Callbacks.Set(TEXT("smoke_edge_softness"),.06f);
     Callbacks.Set(TEXT("smoke_horizontal_shift"),200.f);
    }
    RestoreViewportFocus();return FReply::Handled();
   })
   [SNew(STextBlock).Text(FText::FromString(TEXT("Cold smoke / black center")))
    .Font(FCoreStyle::GetDefaultFontStyle("Bold",10)).ColorAndOpacity(Ivory)]];
  AddSlider(Rows, TEXT("haze_amount"), TEXT("Density"), 0.f, 1.f, .65f, EValueFormat::Percent,
   TEXT("Density of the upper smoke bank; zero disables it."));
  AddSlider(Rows, TEXT("haze_height"), TEXT("Bank height"), 200.f, 1200.f, 350.f, EValueFormat::Centimetres,
   TEXT("Move the smoke bank vertically above the ground."));
  AddSlider(Rows, TEXT("smoke_lower_edge"), TEXT("Lower edge"), .05f, .65f, .28f, EValueFormat::Percent,
   TEXT("Set how far smoke reaches down from the top. Lower values keep more of the frame black."));
  AddSlider(Rows, TEXT("smoke_edge_softness"), TEXT("Edge softness"), .01f, .2f, .06f, EValueFormat::Percent,
   TEXT("Feather the lower boundary of the smoke bank."));
  AddSlider(Rows, TEXT("smoke_horizontal_width"), TEXT("Horizontal width"), .25f, 8.f, 1.f, EValueFormat::Multiplier,
   TEXT("Widen the actual smoke source horizontally, up to 8x, keeping its height and thickness. Very wide changes resize the gas grid after a brief pause in dragging; let the smoke reform."));
  AddSlider(Rows, TEXT("haze_speed"), TEXT("Drift speed"), 0.f, 1.f, .12f, EValueFormat::Percent,
   TEXT("Speed of the downward plume and rising return flow; zero pauses the smoke."));
  AddSlider(Rows, TEXT("smoke_roll"), TEXT("Rolling motion"), 0.f, 1.f, .65f, EValueFormat::Percent,
   TEXT("Adjust the curling and rolling motion within the smoke."));
  AddSlider(Rows, TEXT("smoke_horizontal_shift"), TEXT("Left / right"), -1000.f, 1000.f, 200.f, EValueFormat::Centimetres,
   TEXT("Move the whole smoke bank horizontally. Negative moves left; positive moves right."));
  AddSection(Rows, TEXT("OPTIONAL MIST"), TEXT("Fills the middle; leave off for black"));
  AddSlider(Rows, TEXT("fog_amount"), TEXT("Middle mist"), 0.f, 1.f, 0.f, EValueFormat::Percent,
   TEXT("Optional mist around the rain and mannequin. It fills the middle of the scene; keep it at zero for a black center."));
  Rows=Wet;
  AddSection(Rows, TEXT("WET LOOK"), TEXT("Water beads and flowing trails"));
  Rows->AddSlot().AutoHeight().Padding(0.f,4.f,0.f,12.f)
  [SNew(SButton).ButtonStyle(&ButtonStyle).IsFocusable(false).HAlign(HAlign_Center)
   .OnClicked_Lambda([this](){if(Callbacks.ToggleBodyView)Callbacks.ToggleBodyView();RestoreViewportFocus();return FReply::Handled();})
   [SNew(STextBlock).Text_Lambda([this](){return FText::FromString(Callbacks.BodyView&&Callbacks.BodyView()?TEXT("Return to whole scene"):TEXT("Inspect body close-up"));})
    .Font(FCoreStyle::GetDefaultFontStyle("Bold",10)).ColorAndOpacity(Ivory)]];
  AddSlider(Rows, TEXT("wet_amount"), TEXT("Wetness"), 0.f, 1.f, .65f, EValueFormat::Percent,
   TEXT("Water coating strength; zero restores the dry material."));
  AddSlider(Rows, TEXT("bead_density"), TEXT("Bead density"), 0.f, 1.f, .55f, EValueFormat::Percent,
   TEXT("Amount of pearled droplets on the surface."));
  AddSlider(Rows, TEXT("bead_size"), TEXT("Bead size"), .3f, 3.f, 1.f, EValueFormat::Multiplier,
   TEXT("Scale of the individual water beads."));
  AddSlider(Rows, TEXT("bead_strength"), TEXT("Bead relief"), 0.f, 2.f, .65f, EValueFormat::Multiplier,
   TEXT("Rounded water relief and the strength of its glints."));
  AddSlider(Rows, TEXT("trail_amount"), TEXT("Trails"), 0.f, 1.f, .45f, EValueFormat::Percent,
   TEXT("Amount of elongated runoff and trails behind moving droplets."));
  AddSlider(Rows, TEXT("runoff_speed"), TEXT("Runoff speed"), 0.f, 2.f, .3f, EValueFormat::Multiplier,
   TEXT("Movement of runoff; zero holds the droplets still."));
  Rows=Water;
  AddSection(Rows,TEXT("WATER"),TEXT("How the feet push the liquid"));
  AddSlider(Rows,TEXT("collision_strength"),TEXT("Push strength"),0.f,3.f,1.f,EValueFormat::Multiplier,
   TEXT("Velocity transferred from the mannequin to water. Zero stops new collision forcing; old waves remain until they settle or are cleared."));
  AddSlider(Rows,TEXT("collision_min_speed"),TEXT("Motion threshold"),0.f,20.f,1.f,EValueFormat::Speed,
   TEXT("Ignore horizontal contact speeds below this value. Raise it to reject tiny idle movements. Very slow deliberate movement will also be ignored."));
  AddSlider(Rows,TEXT("collision_softness"),TEXT("Contact softness"),.5f,20.f,4.f,EValueFormat::Centimetres,
   TEXT("Blend collision coupling over this distance inside the collider. Larger values soften contact; small values make it firmer."));
  AddSlider(Rows,TEXT("water_damping"),TEXT("Damping"),0.f,1.f,0.f,EValueFormat::Percent,
   TEXT("Higher values dissipate wave motion faster. Zero preserves the earlier long-lived puddle response."));
  AddSlider(Rows,TEXT("interaction_strength"),TEXT("Wave relief"),0.f,3.f,1.f,EValueFormat::Multiplier,
   TEXT("Visible relief of collision waves in the water and reflections. Does not alter the simulation or rain."));
  Rows->AddSlot().AutoHeight().Padding(0,8,0,4)
  [SNew(SCheckBox).IsChecked_Lambda([this](){return Read(TEXT("water_resting_contact"),0)>.5f?ECheckBoxState::Checked:ECheckBoxState::Unchecked;})
   .ToolTipText(FText::FromString(TEXT("Keep stationary body shapes in the solver, as before. Leave off to gate contact by actual submerged-body movement. Clear waves to compare.")))
   .OnCheckStateChanged_Lambda([this](ECheckBoxState State){if(Callbacks.Set)Callbacks.Set(TEXT("water_resting_contact"),State==ECheckBoxState::Checked?1.f:0.f);RestoreViewportFocus();})
   [SNew(STextBlock).Text(FText::FromString(TEXT("Allow resting contact (legacy)"))).Font(FCoreStyle::GetDefaultFontStyle("Regular",10)).ColorAndOpacity(Ivory)]];
  Rows->AddSlot().AutoHeight().Padding(0,10,0,5)
  [SNew(SButton).ButtonStyle(&ButtonStyle).IsFocusable(false).HAlign(HAlign_Center)
   .OnClicked_Lambda([this](){if(Callbacks.Set){Callbacks.Set(TEXT("collision_strength"),.6f);Callbacks.Set(TEXT("collision_min_speed"),5.f);Callbacks.Set(TEXT("collision_softness"),4.f);Callbacks.Set(TEXT("water_damping"),.3f);Callbacks.Set(TEXT("water_resting_contact"),0);}if(Callbacks.ClearWaves)Callbacks.ClearWaves();RestoreViewportFocus();return FReply::Handled();})
   [SNew(STextBlock).Text(FText::FromString(TEXT("Try calmer contact"))).Font(FCoreStyle::GetDefaultFontStyle("Bold",10)).ColorAndOpacity(Ivory)]];
  Rows->AddSlot().AutoHeight().Padding(0,3,0,8)
  [SNew(SButton).ButtonStyle(&ButtonStyle).IsFocusable(false).HAlign(HAlign_Center)
   .OnClicked_Lambda([this](){if(Callbacks.ClearWaves)Callbacks.ClearWaves();RestoreViewportFocus();return FReply::Handled();})
   [SNew(STextBlock).Text(FText::FromString(TEXT("Clear existing waves"))).Font(FCoreStyle::GetDefaultFontStyle("Regular",10)).ColorAndOpacity(Ivory)]];
  Rows->AddSlot().AutoHeight()[SNew(STextBlock).Text(FText::FromString(TEXT("Start with Motion threshold to filter idle motion.\nUse Damping to shorten the wake. Clear waves\nto compare settings from a calm surface."))).Font(FCoreStyle::GetDefaultFontStyle("Regular",9)).ColorAndOpacity(Muted)];
  Rows=Camera;
  AddSection(Rows,TEXT("CAMERA"),TEXT("Point of view"));
  AddSlider(Rows,TEXT("camera_x"),TEXT("Distance"),-1500.f,-100.f,-465.f,EValueFormat::Centimetres,
   TEXT("Camera position along the view. More negative is farther back."));
  AddSlider(Rows,TEXT("camera_z"),TEXT("Height"),5.f,400.f,64.f,EValueFormat::Centimetres,
   TEXT("Camera height above the liquid."));
  AddSlider(Rows,TEXT("camera_y"),TEXT("Left / right"),-400.f,400.f,35.f,EValueFormat::Centimetres,
   TEXT("Moves the camera sideways."));
  AddSlider(Rows,TEXT("camera_pitch"),TEXT("Tilt up / down"),-30.f,30.f,1.3f,EValueFormat::Degrees,
   TEXT("Positive looks up."));
  AddSlider(Rows,TEXT("camera_yaw"),TEXT("Turn left / right"),-40.f,40.f,0.f,EValueFormat::Degrees,
   TEXT("Turns the camera sideways."));
  AddSlider(Rows,TEXT("camera_fov"),TEXT("Field of view"),15.f,100.f,51.f,EValueFormat::Degrees,
   TEXT("Wider shows more of the scene; narrower zooms in."));
  Rows=Lights;
  AddSection(Rows,TEXT("SPOTLIGHT"),TEXT("The overhead light and its cone"));
  AddSlider(Rows,TEXT("spot_intensity"),TEXT("Brightness"),0.f,80.f,0.f,EValueFormat::Number,
   TEXT("Brightness of the spotlight. It also lights the mannequin from above."));
  AddSlider(Rows,TEXT("spot_outer"),TEXT("Cone width"),20.f,80.f,23.f,EValueFormat::Degrees,
   TEXT("Outer edge of the light cone."));
  AddSlider(Rows,TEXT("spot_inner"),TEXT("Soft edge"),0.f,60.f,9.f,EValueFormat::Degrees,
   TEXT("Where the cone edge starts to fade. Lower is softer."));
  AddSlider(Rows,TEXT("spot_z"),TEXT("Height"),150.f,500.f,258.f,EValueFormat::Centimetres,
   TEXT("Height of the lamp above the floor."));
  AddSlider(Rows,TEXT("spot_x"),TEXT("Back / forward"),-200.f,200.f,0.f,EValueFormat::Centimetres,
   TEXT("Positive moves the lamp away from the camera, behind the mannequin."));
  AddSlider(Rows,TEXT("spot_y"),TEXT("Left / right"),-200.f,200.f,0.f,EValueFormat::Centimetres,
   TEXT("Moves the lamp sideways."));
  AddSlider(Rows,TEXT("spot_lean"),TEXT("Lean left / right"),-20.f,20.f,0.f,EValueFormat::Degrees,
   TEXT("Tilts the whole cone sideways."));
  AddSlider(Rows,TEXT("spot_tilt"),TEXT("Tilt toward / away"),-40.f,40.f,0.f,EValueFormat::Degrees,
   TEXT("Tilts the cone toward or away from the camera."));
  AddSlider(Rows,TEXT("spot_range"),TEXT("Reach"),100.f,2000.f,900.f,EValueFormat::Centimetres,
   TEXT("Distance at which the lamp light ends."));
  AddSlider(Rows,TEXT("spot_falloff"),TEXT("Falloff"),0.f,8.f,0.f,EValueFormat::Number,
   TEXT("Zero is natural inverse-square falloff; higher values fade more evenly to the reach."));
  AddSlider(Rows,TEXT("spot_radius"),TEXT("Bulb size"),0.f,60.f,4.f,EValueFormat::Centimetres,
   TEXT("Size of the bulb. Larger gives softer shadows."));
  AddSlider(Rows,TEXT("spot_g"),TEXT("Tint green"),.5f,1.f,.97f,EValueFormat::Number,
   TEXT("With blue, sets the lamp colour. Both at 1 is pure white."));
  AddSlider(Rows,TEXT("spot_b"),TEXT("Tint blue"),.5f,1.f,.94f,EValueFormat::Number,
   TEXT("With green, sets the lamp colour. Lower blue is warmer."));
  AddSection(Rows,TEXT("HOT SPOT"),TEXT("The red light pool at the feet"));
  AddSlider(Rows,TEXT("pool_intensity"),TEXT("Brightness"),0.f,1000.f,0.f,EValueFormat::Number,
   TEXT("Power of the light that makes the red hot spot."));
  AddSlider(Rows,TEXT("pool_outer"),TEXT("Size"),8.f,45.f,35.f,EValueFormat::Degrees,
   TEXT("Width of the hot spot."));
  AddSlider(Rows,TEXT("pool_x"),TEXT("Back / forward"),-100.f,150.f,0.f,EValueFormat::Centimetres,
   TEXT("Positive moves the hot spot away from the camera."));
  AddSlider(Rows,TEXT("pool_y"),TEXT("Left / right"),-100.f,100.f,0.f,EValueFormat::Centimetres,
   TEXT("Moves the hot spot sideways."));
  AddSlider(Rows,TEXT("pool_z"),TEXT("Height"),80.f,800.f,300.f,EValueFormat::Centimetres,
   TEXT("Height of the hot-spot light. Higher makes its edge sharper."));
  AddSlider(Rows,TEXT("pool_scatter"),TEXT("Light in smoke"),0.f,10.f,0.f,EValueFormat::Number,
   TEXT("How much the hot-spot light shows in the floor smoke and haze."));
  AddSection(Rows,TEXT("HOT SPOT GLOW"),TEXT("Light spreading from the hot spot to the frame edges"));
  AddSlider(Rows,TEXT("glow_light"),TEXT("Brightness"),0.f,300.f,0.f,EValueFormat::Number,
   TEXT("Power of the glow light above the hot spot. Zero switches it off."));
  AddSlider(Rows,TEXT("glow_radius"),TEXT("Reach"),100.f,3000.f,900.f,EValueFormat::Centimetres,
   TEXT("Distance at which the glow has faded completely."));
  AddSlider(Rows,TEXT("glow_falloff"),TEXT("Falloff"),.25f,12.f,2.f,EValueFormat::Number,
   TEXT("Low values spread the light evenly; high values keep it close to the hot spot."));
  AddSlider(Rows,TEXT("glow_z"),TEXT("Height"),5.f,600.f,120.f,EValueFormat::Centimetres,
   TEXT("Height of the glow light above the liquid."));
  AddSlider(Rows,TEXT("glow_g"),TEXT("Tint green"),0.f,1.f,.35f,EValueFormat::Number,
   TEXT("Glow colour with blue. Low values make it red like the pool."));
  AddSlider(Rows,TEXT("glow_b"),TEXT("Tint blue"),0.f,1.f,.3f,EValueFormat::Number,
   TEXT("Glow colour with green."));
  AddSlider(Rows,TEXT("glow_body"),TEXT("Lights the mannequin"),0.f,1.f,0.f,EValueFormat::Number,
   TEXT("One lets the glow light the mannequin too (red underglow)."));
  AddSlider(Rows,TEXT("glow_specular"),TEXT("Highlights"),0.f,1.f,0.f,EValueFormat::Percent,
   TEXT("Shine of the glow on the liquid and metal. Zero leaves no highlight blob."));
  AddSlider(Rows,TEXT("glow_scatter"),TEXT("Glow in smoke"),0.f,10.f,0.f,EValueFormat::Number,
   TEXT("How much the glow lights the floor smoke and haze."));
  AddSlider(Rows,TEXT("bed_glow"),TEXT("Even floor glow"),0.f,1.5f,.32f,EValueFormat::Number,
   TEXT("Light the red floor gives off everywhere, the same at the edges as at the hot spot. Lower it to let the floor fall off to black."));
  AddSection(Rows,TEXT("MANNEQUIN LIGHTS"),TEXT("Lights that only touch the mannequin"));
  AddSlider(Rows,TEXT("studio_gain"),TEXT("Body lights"),0.f,5.f,1.f,EValueFormat::Multiplier,
   TEXT("The soft lights that shape the mannequin."));
  AddSlider(Rows,TEXT("legs_gain"),TEXT("Leg and shoe light"),0.f,2.f,0.f,EValueFormat::Multiplier,
   TEXT("A low light that keeps the legs and shoes visible."));
  AddSection(Rows,TEXT("BACKGROUND LIGHTS"),TEXT("The row of distant lamps on the horizon"));
  AddSlider(Rows,TEXT("horizon_lights"),TEXT("Brightness"),0.f,500.f,0.f,EValueFormat::Number,
   TEXT("Glow of the lamps. Zero switches them off."));
  AddSlider(Rows,TEXT("horizon_count"),TEXT("Number of lamps"),1.f,200.f,48.f,EValueFormat::Number,
   TEXT("How many lamps in the row (before gaps)."));
  AddSlider(Rows,TEXT("horizon_width"),TEXT("Row width"),500.f,20000.f,4000.f,EValueFormat::Centimetres,
   TEXT("Length of the row, left to right."));
  AddSlider(Rows,TEXT("horizon_y"),TEXT("Row left / right"),-3000.f,3000.f,0.f,EValueFormat::Centimetres,
   TEXT("Slides the whole row sideways."));
  AddSlider(Rows,TEXT("horizon_distance"),TEXT("Distance"),500.f,10000.f,3000.f,EValueFormat::Centimetres,
   TEXT("How far behind the mannequin the row stands."));
  AddSlider(Rows,TEXT("horizon_height"),TEXT("Height"),-50.f,500.f,15.f,EValueFormat::Centimetres,
   TEXT("Height of the lamps above the liquid."));
  AddSlider(Rows,TEXT("horizon_size"),TEXT("Lamp size"),.2f,30.f,4.f,EValueFormat::Centimetres,
   TEXT("Diameter of each lamp."));
  AddSlider(Rows,TEXT("horizon_size_var"),TEXT("Size variation"),0.f,1.f,.5f,EValueFormat::Percent,
   TEXT("How much lamp sizes differ."));
  AddSlider(Rows,TEXT("horizon_spacing_var"),TEXT("Spacing irregularity"),0.f,1.f,.6f,EValueFormat::Percent,
   TEXT("Zero spaces the lamps evenly; higher makes the gaps uneven."));
  AddSlider(Rows,TEXT("horizon_gaps"),TEXT("Missing lamps"),0.f,.9f,.15f,EValueFormat::Percent,
   TEXT("Share of lamps left out, for breaks in the row."));
  AddSlider(Rows,TEXT("horizon_depth_var"),TEXT("Depth scatter"),0.f,3000.f,300.f,EValueFormat::Centimetres,
   TEXT("Spreads the lamps nearer and farther, so the row is not one flat line."));
  AddSlider(Rows,TEXT("horizon_height_var"),TEXT("Height scatter"),0.f,200.f,0.f,EValueFormat::Centimetres,
   TEXT("Spreads the lamps up and down."));
  AddSlider(Rows,TEXT("horizon_bright_var"),TEXT("Brightness variation"),0.f,1.f,.7f,EValueFormat::Percent,
   TEXT("How much dimmer some lamps are than others."));
  AddSlider(Rows,TEXT("horizon_stars"),TEXT("Bright lamps"),0.f,1.f,.25f,EValueFormat::Percent,
   TEXT("Share of lamps that are much brighter (these get lens stars)."));
  AddSlider(Rows,TEXT("horizon_star_boost"),TEXT("Bright lamp boost"),1.f,20.f,4.f,EValueFormat::Multiplier,
   TEXT("How much brighter the bright lamps are."));
  AddSlider(Rows,TEXT("horizon_twinkle"),TEXT("Twinkle"),0.f,1.f,.3f,EValueFormat::Percent,
   TEXT("Slow flicker of each lamp, as through warm air."));
  AddSlider(Rows,TEXT("horizon_twinkle_speed"),TEXT("Twinkle speed"),0.f,10.f,1.5f,EValueFormat::Multiplier,
   TEXT("Speed of the flicker."));
  AddSlider(Rows,TEXT("horizon_g"),TEXT("Tint green"),0.f,1.f,.92f,EValueFormat::Number,
   TEXT("Lamp colour with blue. Both at 1 is pure white; lower is warmer."));
  AddSlider(Rows,TEXT("horizon_b"),TEXT("Tint blue"),0.f,1.f,.85f,EValueFormat::Number,
   TEXT("Lamp colour with green."));
  AddSlider(Rows,TEXT("horizon_reflect"),TEXT("Reflected in the liquid"),0.f,1.f,1.f,EValueFormat::Number,
   TEXT("One mirrors the lamps in the liquid; zero hides them from the reflection."));
  AddSlider(Rows,TEXT("horizon_seed"),TEXT("Pattern"),1.f,100.f,7.f,EValueFormat::Number,
   TEXT("Picks another random arrangement of the lamps."));
  Rows=Smoke;
  AddSection(Rows,TEXT("LIGHT CONE"),TEXT("The haze that makes the cone visible"));
  AddSlider(Rows,TEXT("beam_scatter"),TEXT("Cone brightness"),0.f,80.f,1.f,EValueFormat::Number,
   TEXT("How strongly the haze glows in the light."));
  AddSlider(Rows,TEXT("beam_haze"),TEXT("Even haze"),0.f,.08f,0.f,EValueFormat::Number3,
   TEXT("Uniform haze under the moving smoke. Zero switches the cone off."));
  AddSlider(Rows,TEXT("beam_rays"),TEXT("Shaft strength"),0.f,1.f,0.f,EValueFormat::Percent,
   TEXT("Zero gives one even cone; full shows the separate shafts."));
  AddSlider(Rows,TEXT("beam_ray_base"),TEXT("Light between shafts"),0.f,1.2f,.55f,EValueFormat::Number,
   TEXT("Higher values fill the shadow bands between shafts."));
  AddSlider(Rows,TEXT("beam_ray_width"),TEXT("Shaft width"),.4f,2.f,1.f,EValueFormat::Multiplier,
   TEXT("Width of every shaft."));
  AddSlider(Rows,TEXT("beam_ray_irregular"),TEXT("Shaft irregularity"),0.f,1.5f,.5f,EValueFormat::Number,
   TEXT("How much the shafts differ from each other and over time."));
  AddSection(Rows,TEXT("DRIFTING SMOKE"),TEXT("Moving clouds inside the cone"));
  AddSlider(Rows,TEXT("beam_wisp"),TEXT("Amount"),0.f,30.f,0.f,EValueFormat::Number,
   TEXT("Amount of uneven, moving smoke in the cone."));
  AddSlider(Rows,TEXT("beam_wisp_speed"),TEXT("Drift speed"),0.f,8.f,1.f,EValueFormat::Multiplier,
   TEXT("How fast the haze drifts and sinks through the beam."));
  AddSlider(Rows,TEXT("beam_wisp_scale"),TEXT("Cloud size"),60.f,500.f,140.f,EValueFormat::Centimetres,
   TEXT("Size of the drifting clouds."));
  AddSlider(Rows,TEXT("beam_wisp_contrast"),TEXT("Cloud contrast"),0.f,1.f,.6f,EValueFormat::Percent,
   TEXT("Soft even smoke at zero, distinct clouds at full."));
  AddSection(Rows,TEXT("FLOOR SMOKE"),TEXT("Cold smoke lying on the liquid"));
  AddSlider(Rows,TEXT("floor_smoke_amount"),TEXT("Amount"),0.f,1.f,0.f,EValueFormat::Number,
   TEXT("Density of the floor smoke. Zero removes it."));
  AddSlider(Rows,TEXT("floor_smoke_speed"),TEXT("Churn speed"),0.f,6.f,1.f,EValueFormat::Multiplier,
   TEXT("How fast the smoke rolls and folds over itself."));
  AddSlider(Rows,TEXT("floor_smoke_height"),TEXT("Height"),5.f,120.f,36.f,EValueFormat::Centimetres,
   TEXT("Thickness of the layer."));
  AddSlider(Rows,TEXT("floor_smoke_radius"),TEXT("Width"),80.f,3000.f,260.f,EValueFormat::Centimetres,
   TEXT("How far it spreads left and right."));
  AddSlider(Rows,TEXT("floor_smoke_fade"),TEXT("Edge fade"),0.f,1.f,.47f,EValueFormat::Percent,
   TEXT("How gradually the smoke thins out toward its edges. Higher fades from closer to the centre."));
  AddSlider(Rows,TEXT("floor_smoke_depth"),TEXT("Depth"),40.f,2000.f,0.f,EValueFormat::Centimetres,
   TEXT("How far it spreads toward and away from the camera."));
  AddSlider(Rows,TEXT("floor_smoke_x"),TEXT("Back / forward"),0.f,500.f,0.f,EValueFormat::Centimetres,
   TEXT("Positive moves the smoke away from the camera."));
  AddSlider(Rows,TEXT("floor_smoke_scale"),TEXT("Billow size"),30.f,400.f,160.f,EValueFormat::Centimetres,
   TEXT("Size of the billows."));
  AddSlider(Rows,TEXT("floor_smoke_sharp"),TEXT("Wispiness"),.5f,10.f,3.f,EValueFormat::Number,
   TEXT("Higher values break the smoke into separate wisps."));
  AddSlider(Rows,TEXT("floor_smoke_softness"),TEXT("Softness"),0.f,1.f,.6f,EValueFormat::Percent,
   TEXT("Higher values merge the wisps into a veil."));
  Rows=BodyLook;
  AddSection(Rows,TEXT("MATERIAL"),TEXT("Metal finish of the mannequin"));
  AddSlider(Rows,TEXT("body_tint"),TEXT("Body tone"),.3f,4.f,1.f,EValueFormat::Multiplier,
   TEXT("Lighter or darker metal."));
  AddSlider(Rows,TEXT("body_metallic"),TEXT("Metal"),0.f,1.f,.48f,EValueFormat::Percent,
   TEXT("How metallic the body is."));
  AddSlider(Rows,TEXT("body_roughness"),TEXT("Roughness"),.05f,.8f,.3f,EValueFormat::Number,
   TEXT("Lower is a sharper, glossier highlight."));
  Rows=Image;
  AddSection(Rows,TEXT("IMAGE"),TEXT("The final picture"));
  AddSlider(Rows,TEXT("exposure_bias"),TEXT("Brightness"),-3.f,3.f,0.f,EValueFormat::Number,
   TEXT("Overall brightness in stops."));
  AddSlider(Rows,TEXT("bloom_intensity"),TEXT("Glow"),0.f,2.f,.3f,EValueFormat::Number,
   TEXT("Bloom around bright areas."));
  AddSlider(Rows,TEXT("vignette"),TEXT("Vignette"),0.f,1.f,.24f,EValueFormat::Number,
   TEXT("Darkening toward the corners."));
  AddSection(Rows,TEXT("LENS STARS"),TEXT("Star spikes on the brightest points, like a star filter"));
  AddSlider(Rows,TEXT("lens_star"),TEXT("Lens stars"),0.f,1.f,0.f,EValueFormat::Number,
   TEXT("One switches the bloom to the star lens pattern; zero is the standard soft bloom."));
  AddSlider(Rows,TEXT("lens_star_intensity"),TEXT("Star strength"),0.f,5.f,1.f,EValueFormat::Number,
   TEXT("Overall strength of the lens bloom when stars are on."));
  AddSlider(Rows,TEXT("lens_star_size"),TEXT("Star length"),.02f,1.f,.25f,EValueFormat::Number,
   TEXT("Size of the lens pattern relative to the picture height."));
  AddSlider(Rows,TEXT("lens_star_threshold"),TEXT("Star threshold"),0.f,100.f,7.f,EValueFormat::Number,
   TEXT("Only pixels brighter than this are boosted into stars."));
  AddSlider(Rows,TEXT("lens_star_boost"),TEXT("Star boost"),0.f,100.f,15.f,EValueFormat::Number,
   TEXT("How much those brightest pixels are boosted before spreading."));
  Rows=Menu;
  Rows->AddSlot().AutoHeight().Padding(0,3,0,6)
  [SNew(SCheckBox).IsChecked_Lambda([this](){return Read(TEXT("menu_enabled"),1)>.5f?ECheckBoxState::Checked:ECheckBoxState::Unchecked;})
   .OnCheckStateChanged_Lambda([this](ECheckBoxState State){if(Callbacks.Set)Callbacks.Set(TEXT("menu_enabled"),State==ECheckBoxState::Checked?1.f:0.f);RestoreViewportFocus();})
   .ToolTipText(FText::FromString(TEXT("Show the main menu over the live scene. Turn off to inspect the background.")))
   [SNew(STextBlock).Text(FText::FromString(TEXT("Show menu"))).Font(FCoreStyle::GetDefaultFontStyle("Regular",10)).ColorAndOpacity(Ivory)]];
  Rows->AddSlot().AutoHeight().Padding(0,0,0,7)
  [SNew(SButton).ButtonStyle(&ButtonStyle).IsFocusable(false).HAlign(HAlign_Center)
   .ToolTipText(FText::FromString(TEXT("Restore only the menu layout, type, colour and motion to the reference defaults. The scene is unchanged.")))
   .OnClicked_Lambda([this](){ResetMenu();RestoreViewportFocus();return FReply::Handled();})
   [SNew(STextBlock).Text(FText::FromString(TEXT("Reset menu to reference"))).Font(FCoreStyle::GetDefaultFontStyle("Bold",10)).ColorAndOpacity(Ivory)]];
  AddSection(Rows,TEXT("LAYOUT"),TEXT("Position and proportions"));
  Rows->AddSlot().AutoHeight().Padding(0,0,0,5)
  [SNew(STextBlock).Text(FText::FromString(TEXT("Positions and sizes use the 1280 x 720 reference.\nEnter a value or drag its slider. TAB hides this panel."))).Font(FCoreStyle::GetDefaultFontStyle("Regular",8)).ColorAndOpacity(Muted)];
  AddMenuNumber(Rows,TEXT("menu_x"),TEXT("Left / right"),0,1000,112,TEXT("Horizontal panel position in reference pixels."));
  AddMenuNumber(Rows,TEXT("menu_y"),TEXT("Up / down"),0,600,66,TEXT("Vertical panel position in reference pixels."));
  AddMenuNumber(Rows,TEXT("menu_width"),TEXT("Panel width"),260,650,400,TEXT("Width of the frame in reference pixels."));
  AddMenuNumber(Rows,TEXT("menu_height"),TEXT("Panel height"),400,680,544,TEXT("Height of the frame in reference pixels."));
  AddMenuNumber(Rows,TEXT("menu_scale"),TEXT("Overall scale"),.6f,1.3f,1,TEXT("Scale the complete panel, ornaments and lettering together. The panel fits within the window."));
  AddMenuNumber(Rows,TEXT("menu_top"),TEXT("First row height"),60,200,129,TEXT("Distance from the panel top to the first row's centre."));
  AddMenuNumber(Rows,TEXT("menu_row_spacing"),TEXT("Row spacing"),42,90,66,TEXT("Vertical spacing of the regular menu rows."));
  AddSection(Rows,TEXT("APPEARANCE"),TEXT("Glass, fine rules and glow"));
  AddMenuNumber(Rows,TEXT("menu_panel_opacity"),TEXT("Panel opacity"),0,1,.66f,TEXT("Transparency of the dark red panel; zero reveals the scene fully."));
  AddMenuNumber(Rows,TEXT("menu_border_opacity"),TEXT("Border opacity"),0,1,1,TEXT("Strength of the ivory and red frame lines."));
  AddMenuNumber(Rows,TEXT("menu_border_width"),TEXT("Line thickness"),.5f,3,1.5f,TEXT("Thickness of the fine frame and ornament strokes."));
  AddMenuNumber(Rows,TEXT("menu_ornament_scale"),TEXT("Ornament size"),.5f,1.8f,1,TEXT("Size of the curved corners and diamond ornaments."));
  AddMenuNumber(Rows,TEXT("menu_glow"),TEXT("Selection glow"),0,2,1,TEXT("Strength of the active row's soft crimson light and fine bright underline."));
  AddMenuNumber(Rows,TEXT("menu_red"),TEXT("Crimson richness"),0,1,.65f,TEXT("Amount of red in the glass and selected-row treatment."));
  AddSection(Rows,TEXT("TYPE & MOTION"),TEXT("Lettering and transitions"));
  AddMenuNumber(Rows,TEXT("menu_font_size"),TEXT("Letter size"),20,44,34,TEXT("Regular label size in reference pixels; overall scale applies afterward."));
  AddMenuNumber(Rows,TEXT("menu_tracking"),TEXT("Letter spacing"),0,6,3,TEXT("Additional space between letters in reference pixels."));
  AddMenuNumber(Rows,TEXT("menu_selected_scale"),TEXT("Selected label size"),1,1.5f,1.25f,TEXT("Size multiplier for the selected label."));
  AddMenuNumber(Rows,TEXT("menu_text_brightness"),TEXT("Text brightness"),.4f,1.3f,1,TEXT("Brightness of the warm ivory lettering."));
  AddMenuNumber(Rows,TEXT("menu_motion"),TEXT("Glow motion"),0,1,.35f,TEXT("Strength of the slow breathing light. Zero gives a still menu treatment."));
  AddSection(Rows,TEXT("SHOWTIME STYLE"),TEXT("Gold rules, framed selection and title"));
  AddMenuNumber(Rows,TEXT("menu_style"),TEXT("Showtime style"),0,1,0,TEXT("One draws the Showtime menu: gold rules with shells and a glowing framed selection, no panel frame."));
  AddMenuNumber(Rows,TEXT("menu_frame_width"),TEXT("Selection frame width"),80,200,146,TEXT("Half width of the glowing frame around the selected row."));
  AddMenuNumber(Rows,TEXT("title_enabled"),TEXT("Title"),0,1,0,TEXT("Shows the SHOWTIME BABY title."));
  AddMenuNumber(Rows,TEXT("title_x"),TEXT("Title left / right"),0,1280,337,TEXT("Left edge of the title in reference pixels."));
  AddMenuNumber(Rows,TEXT("title_y"),TEXT("Title up / down"),0,600,4,TEXT("Top edge of the title in reference pixels."));
  AddMenuNumber(Rows,TEXT("title_width"),TEXT("Title width"),100,1280,551,TEXT("Width of the title in reference pixels."));
  AddMenuNumber(Rows,TEXT("build_tag"),TEXT("Build tag"),0,1,0,TEXT("Shows the small C17 tag in the bottom right corner."));
  Rows=AllRows;

  SetVisibility(EVisibility::SelfHitTestInvisible);
  // The panel can be dragged by its title bar; its position is kept for the session.
  ChildSlot.HAlign(HAlign_Left).VAlign(VAlign_Top)
  [
   SNew(SBox).Padding_Lambda([this](){return FMargin(PanelPos.X,PanelPos.Y,0.f,0.f);})
   [
   SNew(SBox).WidthOverride(310.f).HeightOverride(668.f)
   [
    SNew(SBorder).BorderImage(&PanelBrush).Padding(FMargin(14.f, 12.f))
    [
     SNew(SVerticalBox)
     + SVerticalBox::Slot().AutoHeight()
     [
      SAssignNew(Header,SBorder).BorderImage(FCoreStyle::Get().GetBrush("NoBorder")).Padding(0.f).Cursor(EMouseCursor::GrabHand)
      .ToolTipText(FText::FromString(TEXT("Drag to move the panel.")))
      .OnMouseButtonDown_Lambda([this](const FGeometry&,const FPointerEvent& E){
       if(E.GetEffectingButton()!=EKeys::LeftMouseButton||!Header)return FReply::Unhandled();
       bDragging=true;return FReply::Handled().CaptureMouse(Header.ToSharedRef());})
      .OnMouseMove_Lambda([this](const FGeometry& G,const FPointerEvent& E){
       if(!bDragging)return FReply::Unhandled();
       const float Scale=FMath::Max(.001f,G.GetAccumulatedLayoutTransform().GetScale());
       PanelPos+=FVector2D(E.GetCursorDelta())/Scale;
       PanelPos.X=FMath::Clamp(PanelPos.X,0.,938.);PanelPos.Y=FMath::Clamp(PanelPos.Y,0.,628.);
       return FReply::Handled();})
      .OnMouseButtonUp_Lambda([this](const FGeometry&,const FPointerEvent&){
       if(!bDragging)return FReply::Unhandled();
       bDragging=false;RestoreViewportFocus();return FReply::Handled().ReleaseMouseCapture();})
      [
      SNew(SHorizontalBox)
      + SHorizontalBox::Slot().FillWidth(1.f)
      [SNew(STextBlock).Text(FText::FromString(TEXT("Scene studio")))
       .Font(FCoreStyle::GetDefaultFontStyle("Bold", 16)).ColorAndOpacity(Ivory)]
      + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
      [SNew(STextBlock).Text(FText::FromString(TEXT("drag   TAB hide")))
       .Font(FCoreStyle::GetDefaultFontStyle("Regular", 9)).ColorAndOpacity(Muted)]
      ]
     ]
     + SVerticalBox::Slot().AutoHeight().Padding(0.f, 3.f, 0.f, 9.f)
     [SNew(STextBlock).Text(FText::FromString(TEXT("Scene & menu / live preview")))
      .Font(FCoreStyle::GetDefaultFontStyle("Regular", 9)).ColorAndOpacity(Muted)]
     + SVerticalBox::Slot().AutoHeight().Padding(0.f, 0.f, 0.f, 10.f)
     [
      SNew(SHorizontalBox)
      + SHorizontalBox::Slot().FillWidth(1.f)[Tab(TEXT("Camera"),0)]
      + SHorizontalBox::Slot().FillWidth(1.f)[Tab(TEXT("Lights"),1)]
      + SHorizontalBox::Slot().FillWidth(1.f)[Tab(TEXT("Smoke"),2)]
      + SHorizontalBox::Slot().FillWidth(1.f)[Tab(TEXT("Floor"),3)]
     ]
     + SVerticalBox::Slot().AutoHeight().Padding(0.f, -8.f, 0.f, 10.f)
     [
      SNew(SHorizontalBox)
      + SHorizontalBox::Slot().FillWidth(1.f)[Tab(TEXT("Body"),4)]
      + SHorizontalBox::Slot().FillWidth(1.f)[Tab(TEXT("Menu"),5)]
      + SHorizontalBox::Slot().FillWidth(1.f)[Tab(TEXT("Image"),6)]
      + SHorizontalBox::Slot().FillWidth(1.f)[Tab(TEXT("Weather"),7)]
     ]
     + SVerticalBox::Slot().FillHeight(1.f)
     [
      SNew(SScrollBox).AllowOverscroll(EAllowOverscroll::No)
      .ScrollBarThickness(FVector2f(3.f, 3.f))
      + SScrollBox::Slot()[Rows]
     ]
     + SVerticalBox::Slot().AutoHeight().Padding(0.f, 7.f, 0.f, 0.f)
     [SNew(SButton).ButtonStyle(&ButtonStyle).IsFocusable(false).HAlign(HAlign_Center)
      .ToolTipText(FText::FromString(TEXT("Return the mannequin to the starting position. Click him in the scene to show the X/Y/Z move handles.")))
      .OnClicked_Lambda([this](){if(Callbacks.ResetPosition)Callbacks.ResetPosition();RestoreViewportFocus();return FReply::Handled();})
      [SNew(STextBlock).Text(FText::FromString(TEXT("Reset position"))).Font(FCoreStyle::GetDefaultFontStyle("Regular",10)).ColorAndOpacity(Ivory)]]
     + SVerticalBox::Slot().AutoHeight().Padding(0.f, 8.f, 0.f, 0.f)
     [
      SNew(SHorizontalBox)
      + SHorizontalBox::Slot().FillWidth(1.f).Padding(0.f, 0.f, 4.f, 0.f)
      [
       SNew(SButton).ButtonStyle(&SaveStyle).IsFocusable(false).HAlign(HAlign_Center)
       .ToolTipText(FText::FromString(TEXT("Save this look for the next launch.")))
       .OnClicked_Lambda([this]() { if (Callbacks.Save) Callbacks.Save(); RestoreViewportFocus(); return FReply::Handled(); })
       [SNew(STextBlock).Text(FText::FromString(TEXT("Save look")))
        .Font(FCoreStyle::GetDefaultFontStyle("Bold", 10)).ColorAndOpacity(Ivory)]
      ]
      + SHorizontalBox::Slot().FillWidth(1.f).Padding(4.f, 0.f, 0.f, 0.f)
      [
       SNew(SButton).ButtonStyle(&ButtonStyle).IsFocusable(false).HAlign(HAlign_Center)
       .ToolTipText(FText::FromString(TEXT("Restore the last saved look.")))
       .OnClicked_Lambda([this]() { if (Callbacks.Revert) Callbacks.Revert(); RestoreViewportFocus(); return FReply::Handled(); })
       [SNew(STextBlock).Text(FText::FromString(TEXT("Revert")))
        .Font(FCoreStyle::GetDefaultFontStyle("Regular", 10)).ColorAndOpacity(Ivory)]
      ]
     ]
     + SVerticalBox::Slot().AutoHeight().Padding(0.f, 6.f, 0.f, 0.f)
     [SNew(STextBlock).Text_Lambda([this]() {
       return Callbacks.StatusText ? Callbacks.StatusText() : FText::FromString(TEXT("Changes are live. Save to keep this look."));
      }).Font(FCoreStyle::GetDefaultFontStyle("Regular", 9)).ColorAndOpacity(Muted).WrapTextAt(282.f)]
     + SVerticalBox::Slot().AutoHeight().Padding(0.f, 6.f, 0.f, 0.f)
     [SNew(STextBlock).Text(FText::FromString(TEXT("Click mannequin: drag XYZ   Esc cancel\nWASD move   Space demo   P pause")))
      .Font(FCoreStyle::GetDefaultFontStyle("Regular", 9)).ColorAndOpacity(Muted)]
    ]
   ]
   ]
  ];
 }

private:
 enum class EValueFormat { Percent, RainPercent, Multiplier, Centimetres, Millimetres, Speed, Number, Number3, Degrees, Seconds };
 int32 ActiveTab=1;
 FVector2D PanelPos{938.f,0.f};bool bDragging=false;TSharedPtr<SBorder> Header;
 FSceneControlsCallbacks Callbacks;
 FSlateRoundedBoxBrush PanelBrush{FLinearColor::Black, 9.f};
 FSliderStyle SliderStyle;
 FButtonStyle ButtonStyle, SaveStyle;
 const FLinearColor Ivory{.9f, .865f, .8f, 1.f};
 const FLinearColor Muted{.40f, .43f, .48f, 1.f};

 float Read(FName Key, float Default) const { return Callbacks.Get ? Callbacks.Get(Key, Default) : Default; }
 TSharedRef<SWidget> Tab(const TCHAR* Label,int32 Index)
 {
  return SNew(SButton).ButtonStyle(&ButtonStyle).ContentPadding(FMargin(3.f,6.f)).IsFocusable(false).HAlign(HAlign_Center)
   .OnClicked_Lambda([this,Index](){SetActiveTab(Index);RestoreViewportFocus();return FReply::Handled();})
   [SNew(STextBlock).Text(FText::FromString(Label)).Font(FCoreStyle::GetDefaultFontStyle("Bold",9))
    .ColorAndOpacity_Lambda([this,Index](){return ActiveTab==Index?Ivory:Muted;})];
 }

 static void RestoreViewportFocus()
 {
  if (FSlateApplication::IsInitialized())
   FSlateApplication::Get().SetAllUserFocusToGameViewport(EFocusCause::SetDirectly);
 }

 void AddSection(TSharedRef<SVerticalBox> Rows, const TCHAR* Name, const TCHAR* Description)
 {
  Rows->AddSlot().AutoHeight().Padding(0.f, 7.f, 0.f, 5.f)
  [
   SNew(SHorizontalBox)
   + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
   [SNew(STextBlock).Text(FText::FromString(Name)).Font(FCoreStyle::GetDefaultFontStyle("Bold", 10))
    .ColorAndOpacity(FLinearColor(.69f, .40f, .32f, 1.f))]
   + SHorizontalBox::Slot().FillWidth(1.f).Padding(8.f, 0.f, 0.f, 0.f).VAlign(VAlign_Center)
   [SNew(STextBlock).Text(FText::FromString(Description)).Font(FCoreStyle::GetDefaultFontStyle("Regular", 8))
    .ColorAndOpacity(Muted)]
  ];
 }

 void ResetMenu()
 {
  if(!Callbacks.Set)return;
  const TPair<const TCHAR*,float> Defaults[]={
   {TEXT("menu_enabled"),1},{TEXT("menu_x"),112},{TEXT("menu_y"),66},
   {TEXT("menu_width"),400},{TEXT("menu_height"),544},{TEXT("menu_scale"),1},
   {TEXT("menu_top"),129},{TEXT("menu_row_spacing"),66},{TEXT("menu_font_size"),34},
   {TEXT("menu_tracking"),3},{TEXT("menu_selected_scale"),1.25f},{TEXT("menu_panel_opacity"),.66f},
   {TEXT("menu_border_opacity"),1},{TEXT("menu_border_width"),1.5f},{TEXT("menu_ornament_scale"),1},
   {TEXT("menu_glow"),1},{TEXT("menu_red"),.65f},{TEXT("menu_text_brightness"),1},{TEXT("menu_motion"),.35f}};
  for(const auto& Pair:Defaults)Callbacks.Set(Pair.Key,Pair.Value);
 }

 void AddMenuNumber(TSharedRef<SVerticalBox> Rows,FName Key,const TCHAR* Label,
  float Min,float Max,float Default,const TCHAR* Tooltip)
 {
  Rows->AddSlot().AutoHeight().Padding(0,1,4,2)
  [SNew(SHorizontalBox)
   + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)
   [SNew(STextBlock).Text(FText::FromString(Label)).Font(FCoreStyle::GetDefaultFontStyle("Regular",10))
    .ColorAndOpacity(Ivory).ToolTipText(FText::FromString(Tooltip))]
   + SHorizontalBox::Slot().AutoWidth()
   [SNew(SBox).WidthOverride(78)
    [SNew(SNumericEntryBox<float>).AllowSpin(false).MinValue(Min).MaxValue(Max)
     .MinFractionalDigits(0).MaxFractionalDigits(2)
     .Value_Lambda([this,Key,Default]()->TOptional<float>{return Read(Key,Default);})
     .OnValueCommitted_Lambda([this,Key,Min,Max](float V,ETextCommit::Type Why){
      if(FMath::IsFinite(V)&&Callbacks.Set)Callbacks.Set(Key,FMath::Clamp(V,Min,Max));
      if(Why==ETextCommit::OnEnter)RestoreViewportFocus();
     }).ToolTipText(FText::FromString(Tooltip))]]];
  Rows->AddSlot().AutoHeight().Padding(0,0,4,3)
  [SNew(SBox).HeightOverride(15)
   [SNew(SSlider).Style(&SliderStyle).IsFocusable(false).IndentHandle(false)
    .SliderBarColor(FLinearColor(.18f,.115f,.12f,1)).SliderHandleColor(FLinearColor(.8f,.69f,.56f,1))
    .Value_Lambda([this,Key,Min,Max,Default](){return (FMath::Clamp(Read(Key,Default),Min,Max)-Min)/(Max-Min);})
    .OnValueChanged_Lambda([this,Key,Min,Max](float V){if(Callbacks.Set)Callbacks.Set(Key,FMath::Lerp(Min,Max,V));})
    .OnMouseCaptureEnd_Lambda([](){RestoreViewportFocus();})
    .ToolTipText(FText::FromString(Tooltip))]];
 }

 void AddSlider(TSharedRef<SVerticalBox> Rows, FName Key, const TCHAR* Label,
  float Min, float Max, float Default, EValueFormat Format, const TCHAR* Tooltip)
 {
  Rows->AddSlot().AutoHeight().Padding(0.f, 0.f, 4.f, 2.f)
  [
   SNew(SVerticalBox)
   + SVerticalBox::Slot().AutoHeight()
   [
    SNew(SHorizontalBox)
    + SHorizontalBox::Slot().FillWidth(1.f)
    [SNew(STextBlock).Text(FText::FromString(Label)).Font(FCoreStyle::GetDefaultFontStyle("Regular", 10))
     .ColorAndOpacity(Ivory).ToolTipText(FText::FromString(Tooltip))]
    + SHorizontalBox::Slot().AutoWidth()
    [SNew(STextBlock).Text_Lambda([this, Key, Default, Format]() {
      const float V = Read(Key, Default);
      if (Format == EValueFormat::Number) return FText::FromString(FString::Printf(TEXT("%.2f"), V));
      if (Format == EValueFormat::Number3) return FText::FromString(FString::Printf(TEXT("%.3f"), V));
      if (Format == EValueFormat::Seconds) return FText::FromString(FString::Printf(TEXT("%.2f s"), V));
      if (Format == EValueFormat::Degrees) return FText::FromString(FString::Printf(TEXT("%.1f deg"), V));
      if (Format == EValueFormat::Speed) return FText::FromString(FString::Printf(TEXT("%.1f cm/s"), V));
      if (Format == EValueFormat::Centimetres) return FText::FromString(FString::Printf(TEXT("%.0f cm"), V));
      if (Format == EValueFormat::Millimetres) return FText::FromString(FString::Printf(TEXT("%.2f mm"), V*10.f));
      if (Format == EValueFormat::Multiplier) return FText::FromString(FString::Printf(TEXT("%.2fx"), V));
      if (Format == EValueFormat::RainPercent) return FText::FromString(FString::Printf(TEXT("%.0f%%"), V * 25.f));
      return FText::FromString(FString::Printf(TEXT("%.0f%%"), V * 100.f));
     }).Font(FCoreStyle::GetDefaultFontStyle("Regular", 9)).ColorAndOpacity(Muted)]
   ]
   + SVerticalBox::Slot().AutoHeight()
   [
    SNew(SBox).HeightOverride(15.f)
    [
     SNew(SSlider).Style(&SliderStyle).IsFocusable(false).IndentHandle(false)
     .SliderBarColor(FLinearColor(.18f, .115f, .12f, 1.f))
     .SliderHandleColor(FLinearColor(.8f, .69f, .56f, 1.f))
     .Value_Lambda([this, Key, Min, Max, Default]() { return (FMath::Clamp(Read(Key, Default), Min, Max) - Min) / (Max - Min); })
     .OnValueChanged_Lambda([this, Key, Min, Max](float V) { if (Callbacks.Set) Callbacks.Set(Key, FMath::Lerp(Min, Max, V)); })
     .OnMouseCaptureEnd_Lambda([]() { RestoreViewportFocus(); })
     .ToolTipText(FText::FromString(Tooltip))
    ]
   ]
  ];
 }
};

inline TSharedRef<SSceneControls> MakeSceneControls(FSceneControlsCallbacks Callbacks)
{
 return SNew(SSceneControls).Callbacks(MoveTemp(Callbacks));
}
