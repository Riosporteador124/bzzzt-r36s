using System;
using System.Collections.Generic;
using System.Reflection;
using System.Runtime.InteropServices;
using UnityEngine;
using InControl;

public sealed class BzzztPad : InputDevice {
 [DllImport("ironmeat_input",CallingConvention=CallingConvention.Cdecl)]
 static extern void ironmeat_input_snapshot(IntPtr p);
 static readonly IntPtr buf=Marshal.AllocHGlobal(160);
 static readonly float[] axes=new float[8];
 static readonly int[] ids={19,20,21,22,15,16,17,18,101,100,11,12,13,14};
 static readonly int[] mask={1,2,4,8,16,32,64,128,256,512,4096,8192,16384,32768};
 static bool trace=Environment.GetEnvironmentVariable("BZZZT_TRACE")=="1";
 float next;
 public BzzztPad():base("Xbox 360 Controller"){
  DeviceClass=InputDeviceClass.Controller;DeviceStyle=InputDeviceStyle.Xbox360;
  string[] labels={"B","A","Y","X","L1","R1","L2","R2","Start","Select","Up","Down","Left","Right"};
  for(int i=0;i<ids.Length;i++) AddControl((InputControlType)ids[i],labels[i]);
  for(int id=1;id<=4;id++)AddControl((InputControlType)id,((InputControlType)id).ToString());
 }
 public static void Attach(){
   InputManager.AttachDevice(new BzzztPad());
   QualitySettings.vSyncCount=0;
   Application.targetFrameRate=60;
   BzzztOpt.Ensure();
   Debug.Log("[Bzzzt] ARM SDL connected");
 }
 public override void Update(ulong tick,float dt){
  ironmeat_input_snapshot(buf);
  int v=Marshal.ReadInt32(buf);
  Marshal.Copy(IntPtr.Add(buf,8),axes,0,8);
  if(axes[4]>.45f)v|=32768;
  if(axes[4]<-.45f)v|=16384;
  if(axes[5]>.45f)v|=8192;
  if(axes[5]<-.45f)v|=4096;
  if(axes[6]>.4f)v|=64;
  if(axes[7]>.4f)v|=128;
  for(int j=0;j<ids.Length;j++)UpdateWithState((InputControlType)ids[j],(v&mask[j])!=0,tick,dt);
  float x=axes[0],y=-axes[1];
  if(Math.Abs(x)<.22f)x=0;
  if(Math.Abs(y)<.22f)y=0;
  UpdateLeftStickWithValue(new Vector2(x,y),tick,dt);
  if(trace&&Time.unscaledTime>next){
   next=Time.unscaledTime+1;
   var sc=UnityEngine.SceneManagement.SceneManager.GetActiveScene();
   var pl=GameObject.Find("Player");
   Debug.Log("[Bzzzt] "+sc.name+" "+Screen.width+"x"+Screen.height+" inputs="+v+" x="+x+" y="+y+" pos="+(pl?pl.transform.position.ToString():"-"));
  }
 }
}

public sealed class BzzztOpt : MonoBehaviour {
 static BzzztOpt inst;
 static Type tPixCam, tCamMov, tIngameBar, tAudioSpec, tAudioSpecAnim, tPlayer, tMain, tBubble, tFade;
 static FieldInfo fPixCam, fPixImg, fPixCanvas;
 static FieldInfo fCamBg, fCamMid, fCamFront, fCamBack3d;
 static FieldInfo fCamPix0, fCamPix1, fCamPix2;
 static FieldInfo fBarTimeText, fBarTimerSpr, fBarTimerSprBack, fBarTimerSprKo, fBarTimerAnim;
 static FieldInfo fBubText, fBubImg, fBubTrans, fBubSkip, fBubSkipInfo;
 static FieldInfo fPlayerLevel;
 static FieldInfo fFadeShown;
 static FieldInfo fMainFade, fMainPause, fMainDebug, fMainConf, fMainMenu, fMainSettings, fMainSlots, fMainLvlSel, fMainNext, fMainRedef, fMainCredits, fMainInfo, fMainBubble, fMainBar;
 static MethodInfo mPlayerGet, mAudioSpecGet, mMainGet;
 static bool reflected;

 object lastLevel;
 UnityEngine.Object cachedCamMov;
 UnityEngine.Object cachedMain;
 Camera camFade, camCanvas, camBubbleCanvas;
 GameObject[] menuRoots;
 CanvasGroup skipCg, skipInfoCg;
 Component fadeObj;
 bool isolatedBar, isolatedBubble, initDone;
 float fadeKeepUntil, canvasKeepUntil;

 // Per-PixelatedCamera dynamic tracking (0=Middle, 1=Front, 2=Back)
 Camera[] pixCams = new Camera[3];
 Behaviour[] pixImgs = new Behaviour[3];
 Canvas[] pixCanvases = new Canvas[3];
 bool[] pixStatic = new bool[3];
 ParticleSystem[][] pixPS = new ParticleSystem[3][];

 bool lastPause, lastConfActive;

 public static void Ensure(){
  if(inst!=null) return;
  if(Environment.GetEnvironmentVariable("BZZZT_OPT")=="0") return;
  var go=new GameObject("__BzzztOpt");
  DontDestroyOnLoad(go);
  inst=go.AddComponent<BzzztOpt>();
 }

 static void InitRef(){
  if(reflected) return;
  reflected=true;
  const BindingFlags BF=BindingFlags.Public|BindingFlags.NonPublic|BindingFlags.Instance|BindingFlags.Static;
  tPixCam=Type.GetType("PixelatedCamera, Assembly-CSharp");
  tCamMov=Type.GetType("CameraMovement, Assembly-CSharp");
  tIngameBar=Type.GetType("IngameBar, Assembly-CSharp");
  tAudioSpec=Type.GetType("AudioSpectrum, Assembly-CSharp");
  tAudioSpecAnim=Type.GetType("AudioSpectrumAnimator, Assembly-CSharp");
  tPlayer=Type.GetType("Player, Assembly-CSharp");
  tMain=Type.GetType("Main, Assembly-CSharp");
  tBubble=Type.GetType("BubbleManager, Assembly-CSharp");
  tFade=Type.GetType("FadeScreen, Assembly-CSharp");
  if(tPixCam!=null){
   fPixCam=tPixCam.GetField("PixCam",BF);
   fPixImg=tPixCam.GetField("ImageTexture",BF);
   fPixCanvas=tPixCam.GetField("ImageCanvas",BF);
  }
  if(tCamMov!=null){
   fCamBg=tCamMov.GetField("CameraBackground",BF);
   fCamMid=tCamMov.GetField("CameraMiddle",BF);
   fCamFront=tCamMov.GetField("CameraFront",BF);
   fCamBack3d=tCamMov.GetField("CameraBack3d",BF);
   fCamPix0=tCamMov.GetField("PixelatedCameraInstance",BF);
   fCamPix1=tCamMov.GetField("PixelatedCameraFrontInstance",BF);
   fCamPix2=tCamMov.GetField("PixelatedCameraBackInstance",BF);
  }
  if(tIngameBar!=null){
   fBarTimeText=tIngameBar.GetField("TimeText",BF);
   fBarTimerSpr=tIngameBar.GetField("TimerSprite",BF);
   fBarTimerSprBack=tIngameBar.GetField("TimerSpriteBack",BF);
   fBarTimerSprKo=tIngameBar.GetField("TimerSpriteKo",BF);
   fBarTimerAnim=tIngameBar.GetField("TimerAnimator",BF);
  }
  if(tBubble!=null){
   fBubText=tBubble.GetField("BubbleText",BF);
   fBubImg=tBubble.GetField("BubbleImage",BF);
   fBubTrans=tBubble.GetField("BubbleTransparencyCanvas",BF);
   fBubSkip=tBubble.GetField("SkipCanvas",BF);
   fBubSkipInfo=tBubble.GetField("SkipInfoCanvas",BF);
  }
  if(tPlayer!=null){
   mPlayerGet=tPlayer.GetMethod("Get",BF);
   fPlayerLevel=tPlayer.GetField("LevelDefinitionScript",BF);
  }
  if(tAudioSpec!=null) mAudioSpecGet=tAudioSpec.GetMethod("get_Instance",BF);
  if(tFade!=null) fFadeShown=tFade.GetField("IsShown",BF);
  if(tMain!=null){
   mMainGet=tMain.GetMethod("Get",BF);
   fMainFade=tMain.GetField("FadeScreenInstance",BF);
   fMainPause=tMain.GetField("Pause",BF);
   fMainDebug=tMain.GetField("DebugInfo",BF);
   fMainConf=tMain.GetField("ConfirmationDialogInstance",BF);
   fMainMenu=tMain.GetField("MainMenuInstance",BF);
   fMainSettings=tMain.GetField("SettingsInstance",BF);
   fMainSlots=tMain.GetField("SaveSlotsInstance",BF);
   fMainLvlSel=tMain.GetField("LevelSelectInstance",BF);
   fMainNext=tMain.GetField("NextLevelInstance",BF);
   fMainRedef=tMain.GetField("RedefineKeysInstance",BF);
   fMainCredits=tMain.GetField("CreditsInstance",BF);
   fMainInfo=tMain.GetField("InfoMessageManagerInstance",BF);
   fMainBubble=tMain.GetField("BubbleManagerInstance",BF);
   fMainBar=tMain.GetField("IngameBarInstance",BF);
  }
 }

 static int AddSubCanvas(GameObject go){
  if(go==null) return 0;
  if(go.GetComponent<Canvas>()==null){
   var c=go.AddComponent<Canvas>();
   c.overrideSorting=false;
   return 1;
  }
  return 0;
 }
 static int AddSubCanvas(object compObj){
  var comp=compObj as Component;
  return comp!=null ? AddSubCanvas(comp.gameObject) : 0;
 }

 void InitMainRefs(){
  if(cachedMain==null && mMainGet!=null){
   try{ cachedMain=mMainGet.Invoke(null,null) as UnityEngine.Object; }catch{}
  }
  if(cachedMain==null) return;
  if(!isolatedBar && fMainBar!=null){
   var bar=fMainBar.GetValue(cachedMain) as Component;
   if(bar!=null){
    isolatedBar=true;
    int added=0;
    if(fBarTimeText!=null){
     var tt=fBarTimeText.GetValue(bar) as Component;
     if(tt!=null){
      added+=AddSubCanvas(tt.gameObject);
      if(tt.transform.parent!=null) added+=AddSubCanvas(tt.transform.parent.gameObject);
     }
    }
    if(fBarTimerSpr!=null) added+=AddSubCanvas(fBarTimerSpr.GetValue(bar));
    if(fBarTimerSprBack!=null) added+=AddSubCanvas(fBarTimerSprBack.GetValue(bar));
    if(fBarTimerSprKo!=null) added+=AddSubCanvas(fBarTimerSprKo.GetValue(bar));
    if(fBarTimerAnim!=null) added+=AddSubCanvas(fBarTimerAnim.GetValue(bar));
    Debug.Log("[BzzztOpt] Isolated IngameBar sub-canvases: +"+added);
   }
  }
  if(!isolatedBubble && fMainBubble!=null){
   var bub=fMainBubble.GetValue(cachedMain) as Component;
   if(bub!=null){
    isolatedBubble=true;
    int added=0;
    if(fBubText!=null) added+=AddSubCanvas(fBubText.GetValue(bub));
    if(fBubTrans!=null) added+=AddSubCanvas(fBubTrans.GetValue(bub));
    if(fBubSkip!=null){
     skipCg=fBubSkip.GetValue(bub) as CanvasGroup;
     if(skipCg!=null) added+=AddSubCanvas(skipCg.gameObject);
    }
    if(fBubSkipInfo!=null){
     skipInfoCg=fBubSkipInfo.GetValue(bub) as CanvasGroup;
     if(skipInfoCg!=null) added+=AddSubCanvas(skipInfoCg.gameObject);
    }
    Debug.Log("[BzzztOpt] Isolated Bubble/Skip sub-canvases: +"+added);
   }
  }
  if(fadeObj==null && fMainFade!=null) fadeObj=fMainFade.GetValue(cachedMain) as Component;
  if(camFade==null || camCanvas==null){
   var mainComp=cachedMain as Component;
   if(mainComp!=null){
    var cams=mainComp.GetComponentsInChildren<Camera>(true);
    for(int i=0;i<cams.Length;i++){
     var c=cams[i];
     if(c==null) continue;
     c.allowHDR=false;
     c.useOcclusionCulling=false;
     if(c.name=="CameraFade") camFade=c;
     else if(c.name=="CameraCanvas") camCanvas=c;
     else if(c.name=="CameraBubbleCanvas") camBubbleCanvas=c;
    }
   }
  }
  if(menuRoots==null){
   var list=new List<GameObject>();
   FieldInfo[] mfs={fMainMenu,fMainSettings,fMainSlots,fMainLvlSel,fMainConf,fMainNext,fMainRedef,fMainCredits};
   for(int i=0;i<mfs.Length;i++){
    if(mfs[i]==null) continue;
    var comp=mfs[i].GetValue(cachedMain) as Component;
    if(comp!=null && comp.gameObject!=null) list.Add(comp.gameObject);
   }
   // Also find TutorialText / CreditsOld / ImageBackTV under MainScript/Canvas
   var mainComp=cachedMain as Component;
   if(mainComp!=null){
    var cvTr=mainComp.transform.Find("Canvas");
    if(cvTr!=null){
     string[] extra={"TutorialText","CreditsOld","ImageBackTV"};
     for(int i=0;i<extra.Length;i++){
      var t=cvTr.Find(extra[i]);
      if(t!=null) list.Add(t.gameObject);
     }
    }
   }
   menuRoots=list.ToArray();
  }
 }

 static void SetPixEnabled(Camera cam, Behaviour img, Canvas cv, bool on){
  if(cam!=null && cam.enabled!=on) cam.enabled=on;
  if(img!=null && img.enabled!=on) img.enabled=on;
  if(cv!=null && cv.enabled!=on) cv.enabled=on;
 }

 void OnLevelChanged(object curLevel){
  InitMainRefs();
  if(cachedCamMov==null && tCamMov!=null) cachedCamMov=FindObjectOfType(tCamMov);
  float now=Time.unscaledTime;
  fadeKeepUntil=now+1.8f;
  canvasKeepUntil=now+4.0f;

  // Disable HDR & occlusion culling on all active cameras
  var allCams=Camera.allCameras;
  for(int i=0;i<allCams.Length;i++){
   if(allCams[i]!=null){ allCams[i].allowHDR=false; allCams[i].useOcclusionCulling=false; }
  }

  var allRends=new List<Renderer>(128);
  var lvlComp=curLevel as Component;
  if(lvlComp!=null && lvlComp.gameObject!=null){
   allRends.AddRange(lvlComp.gameObject.GetComponentsInChildren<Renderer>(false));
  }
  if(mPlayerGet!=null){
   try{
    var plComp=mPlayerGet.Invoke(null,null) as Component;
    if(plComp!=null && plComp.gameObject!=null){
     allRends.AddRange(plComp.gameObject.GetComponentsInChildren<Renderer>(false));
    }
   }catch{}
  }

  int activeLayers=0;
  for(int i=0;i<allRends.Count;i++){
   var r=allRends[i];
   if(r==null || !r.enabled || !r.gameObject.activeInHierarchy) continue;
   var sr=r as SpriteRenderer;
   if(sr!=null && sr.sprite==null) continue;
   var mr=r as MeshRenderer;
   if(mr!=null){
    var mf=mr.GetComponent<MeshFilter>();
    if(mf==null || mf.sharedMesh==null) continue;
   }
   activeLayers|=(1<<r.gameObject.layer);
  }

  string pixInfo="";
  if(cachedCamMov!=null && fPixCam!=null){
   FieldInfo[] pfs={fCamPix0,fCamPix1,fCamPix2};
   for(int i=0;i<3;i++){
    pixCams[i]=null; pixImgs[i]=null; pixCanvases[i]=null; pixStatic[i]=false; pixPS[i]=null;
    if(pfs[i]==null) continue;
    var pc=pfs[i].GetValue(cachedCamMov) as Component;
    if(pc==null) continue;
    var cam=fPixCam.GetValue(pc) as Camera;
    if(cam==null) continue;
    cam.allowHDR=false;
    cam.useOcclusionCulling=false;
    var img=fPixImg!=null ? fPixImg.GetValue(pc) as Behaviour : null;
    var cv=fPixCanvas!=null ? fPixCanvas.GetValue(pc) as Canvas : null;
    pixCams[i]=cam; pixImgs[i]=img; pixCanvases[i]=cv;

    int mask=cam.cullingMask;
    bool hasStatic=false, has3D=false;
    var psList=new List<ParticleSystem>();
    string hitNames="";
    for(int j=0;j<allRends.Count;j++){
     var r=allRends[j];
     if(r==null || !r.enabled || !r.gameObject.activeInHierarchy) continue;
     if(((1<<r.gameObject.layer) & mask)==0) continue;
     var sr=r as SpriteRenderer;
     if(sr!=null && sr.sprite==null) continue;
     var mr=r as MeshRenderer;
     if(mr!=null){
      var mf=mr.GetComponent<MeshFilter>();
      if(mf==null || mf.sharedMesh==null) continue;
      has3D=true; hasStatic=true;
     } else if(r is SkinnedMeshRenderer){
      has3D=true; hasStatic=true;
     } else if(r is ParticleSystemRenderer){
      var ps=r.GetComponent<ParticleSystem>();
      if(ps!=null) psList.Add(ps);
     } else {
      hasStatic=true;
     }
     if(hitNames.Length<80) hitNames+=(hitNames.Length>0?",":"")+r.name+"("+r.GetType().Name[0]+")";
    }
    // Depth texture pass (fb6) is ONLY needed for 3D meshes (Outline3d)!
    if(!has3D && cam.depthTextureMode!=DepthTextureMode.None){
     cam.depthTextureMode=DepthTextureMode.None;
    } else if(has3D && i==0 && cam.depthTextureMode!=DepthTextureMode.Depth){
     cam.depthTextureMode=DepthTextureMode.Depth;
    }
    // Note: PixelatedCameraMiddle (i==0) can receive dynamically spawned jump/explosion particles in gameplay.
    // Keep it enabled if static OR if any cached PS exists; only cull Back/Front cleanly when PS count==0.
    pixStatic[i]=hasStatic;
    pixPS[i]=psList.Count>0 ? psList.ToArray() : null;
    bool onNow=hasStatic;
    if(!onNow && pixPS[i]!=null){
     for(int j=0;j<pixPS[i].Length;j++) if(pixPS[i][j].particleCount>0){ onNow=true; break; }
    }
    SetPixEnabled(cam,img,cv,onNow);
    pixInfo+=" "+pc.name+"(st="+(hasStatic?1:0)+",3d="+(has3D?1:0)+",ps="+psList.Count+",["+hitNames+"])";
   }
  }

  int secOn=0, secTot=0;
  if(cachedCamMov!=null){
   Camera mainCam=Camera.main;
   if(mainCam!=null){ mainCam.allowHDR=false; mainCam.useOcclusionCulling=false; }
   FieldInfo[] cfs={fCamBg,fCamMid,fCamFront,fCamBack3d};
   for(int i=0;i<cfs.Length;i++){
    if(cfs[i]==null) continue;
    var cam=cfs[i].GetValue(cachedCamMov) as Camera;
    if(cam==null || cam==mainCam) continue;
    cam.allowHDR=false; cam.useOcclusionCulling=false;
    secTot++;
    bool clearsBg=(cam.clearFlags==CameraClearFlags.SolidColor || cam.clearFlags==CameraClearFlags.Skybox);
    bool need=clearsBg || ((activeLayers & cam.cullingMask)!=0);
    if(need) secOn++;
    if(cam.enabled!=need) cam.enabled=need;
   }
  }

  bool specOn=false;
  if(tAudioSpec!=null && mAudioSpecGet!=null){
   try{
    var sp=mAudioSpecGet.Invoke(null,null) as Behaviour;
    if(sp!=null){
     if(lvlComp!=null && tAudioSpecAnim!=null){
      specOn=(lvlComp.gameObject.GetComponentInChildren(tAudioSpecAnim,false)!=null);
     }
     if(sp.enabled!=specOn) sp.enabled=specOn;
    }
   }catch{}
  }

  Debug.Log("[BzzztOpt] level="+(curLevel!=null?curLevel.ToString():"none")+" r="+allRends.Count+" pix:"+pixInfo+" | sec="+secOn+"/"+secTot+" audioSpec="+(specOn?1:0));
 }

 void LateUpdate(){
  InitRef();
  if(QualitySettings.vSyncCount!=0) QualitySettings.vSyncCount=0;
  object curLevel=null;
  if(mPlayerGet!=null && fPlayerLevel!=null){
   try{
    var pl=mPlayerGet.Invoke(null,null);
    if(pl!=null) curLevel=fPlayerLevel.GetValue(pl);
   }catch{}
  }
  if(!initDone || !ReferenceEquals(curLevel,lastLevel)){
   initDone=true;
   lastLevel=curLevel;
   OnLevelChanged(curLevel);
  }
  if(cachedMain==null) InitMainRefs();

  float now=Time.unscaledTime;

  // Dynamic per-frame check for particle-only PixelatedCameras (nanosecond integer check)
  for(int i=0;i<3;i++){
   if(pixCams[i]==null || pixStatic[i]) continue;
   bool on=false;
   var arr=pixPS[i];
   if(arr!=null){
    for(int j=0;j<arr.Length;j++){
     if(arr[j]!=null && arr[j].particleCount>0){ on=true; break; }
    }
   }
   SetPixEnabled(pixCams[i],pixImgs[i],pixCanvases[i],on);
  }

  // Dynamic CameraFade culling (keep active whenever FadeScreen.IsShown or within 1.4s after)
  if(camFade!=null && fadeObj!=null && fFadeShown!=null){
   bool showing=(bool)fFadeShown.GetValue(fadeObj);
   if(showing) fadeKeepUntil=now+1.4f;
   bool wantFade=(now<=fadeKeepUntil);
   if(camFade.enabled!=wantFade) camFade.enabled=wantFade;
  }

  // Dynamic CameraCanvas culling (only needed when a menu/dialog/skip/title/debug is visible)
  if(camCanvas!=null && menuRoots!=null){
   bool wantCanvas=(now<=canvasKeepUntil);
   if(!wantCanvas && cachedMain!=null && fMainDebug!=null && (bool)fMainDebug.GetValue(cachedMain)) wantCanvas=true;
   if(!wantCanvas && skipCg!=null && skipCg.alpha>0.005f) wantCanvas=true;
   if(!wantCanvas && skipInfoCg!=null && skipInfoCg.alpha>0.005f) wantCanvas=true;
   if(!wantCanvas){
    for(int i=0;i<menuRoots.Length;i++){
     if(menuRoots[i]!=null && menuRoots[i].activeSelf){ wantCanvas=true; break; }
    }
   }
   if(camCanvas.enabled!=wantCanvas) camCanvas.enabled=wantCanvas;
  }

  // Diagnostic trace for Pause state transitions (once per change)
  if(cachedMain!=null && fMainPause!=null && fMainConf!=null){
   bool p=(bool)fMainPause.GetValue(cachedMain);
   var cc=fMainConf.GetValue(cachedMain) as Component;
   bool ca=(cc!=null && cc.gameObject.activeSelf);
   if(p!=lastPause || ca!=lastConfActive){
    lastPause=p; lastConfActive=ca;
    Debug.Log("[BzzztOpt] pause="+p+" confActive="+ca+" camCanvas="+(camCanvas!=null?camCanvas.enabled.ToString():"null")+" frame="+Time.frameCount);
   }
  }
 }
}
