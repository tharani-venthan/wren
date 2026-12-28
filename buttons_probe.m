#import <Cocoa/Cocoa.h>
static NSWindow* w; static NSString* a(void){NSMutableString*s=[NSMutableString string];for(int b=0;b<3;b++)[s appendFormat:@"%.1f ",[w standardWindowButton:b].alphaValue];return s;}
static void hide(void){for(int b=0;b<3;b++)[[w standardWindowButton:b] setAlphaValue:0];}
static void spin(void){[[NSRunLoop currentRunLoop] runUntilDate:[NSDate dateWithTimeIntervalSinceNow:0.2]];}
#define T(name,code) hide();spin();NSLog(@"%-34s before %@",name,a());code;spin();NSLog(@"%-34s after  %@",name,a());
int main(){@autoreleasepool{[NSApplication sharedApplication];[NSApp setActivationPolicy:NSApplicationActivationPolicyProhibited];
w=[[NSWindow alloc]initWithContentRect:NSMakeRect(-5000,-5000,800,600) styleMask:NSWindowStyleMaskTitled|NSWindowStyleMaskClosable|NSWindowStyleMaskMiniaturizable|NSWindowStyleMaskResizable|NSWindowStyleMaskFullSizeContentView backing:NSBackingStoreBuffered defer:NO];
NSView* f=w.contentView.superview;NSLog(@"%@ start %@",f.class,a());
T("needsLayout + layoutIfNeeded",f.needsLayout=YES;[f layoutSubtreeIfNeeded]);
T("title changed",w.title=@"Another page";[f layoutSubtreeIfNeeded]);
T("resized",[w setFrame:NSMakeRect(-5000,-5000,900,650) display:YES]);
T("appearance dark",w.appearance=[NSAppearance appearanceNamed:NSAppearanceNameDarkAqua];[f layoutSubtreeIfNeeded]);
T("titlebar transparent",w.titlebarAppearsTransparent=YES;[f layoutSubtreeIfNeeded]);
T("document edited",w.documentEdited=YES;w.documentEdited=NO;[f layoutSubtreeIfNeeded]);
SEL r=NSSelectorFromString(@"_resetTitleBarButtons");if([f respondsToSelector:r]){T("_resetTitleBarButtons",((void(*)(id,SEL))[f methodForSelector:r])(f,r))}
}}
