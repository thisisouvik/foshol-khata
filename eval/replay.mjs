// Render from the checked-in synthetic transcript only. Run from repository root.
import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import { execFileSync } from "node:child_process";

const scenes = [
  [0,"A diary for every plot","A farmer in Gosaba wants to keep track of a rice field between visits. The diary opens in Bengali or English.",[4,5]],
  [2,"Ask before saving","After the farmer agrees to keep records, the bot asks for the village. The farmer can decline instead."],
  [6,"Check the details","The farmer names the plot North and enters a planting date. The bot reads everything back before saving."],
  [7,"Save the rice plot","A confirmed entry goes into a separate Geniffy space for this test farmer."],
  [9,"Choose a reminder","Reminders need separate consent. The farmer can turn them off in the chat."],
  [10,"Plan a field check","The farmer wants to inspect the field bunds. The bot checks whether the work is planned or already done."],
  [12,"Review the plan","The test clock starts on 13 December. The farmer chooses today and checks the date before saving."],
  [13,"Set a follow-up","The plan is saved. The scheduler sets a check-in for the next morning at 9 am in India."],
  [14,"Reopen the diary","We reopen SQLite and start a new conversation handler. The saved plot comes back from Geniffy."],
  [15,"Recover the plan","The farmer can see the task and its original date without entering either again."],
  [16,"Move ahead one day","We advance the test clock. The reminder goes to a simulated Telegram recipient, asking if the work is done.",[1,2,4]],
  [17,"Ask what changed","The farmer confirms completion. The bot asks about the result instead of assuming the field improved."],
  [19,"Record the outcome","After confirmation, the diary links the improvement reported on 14 December to the original plan."],
  [20,"Use the field record","The next water check includes the recent outcome, a dated observation and a reference to the IRRI guide.",[3,5,8]],
  [22,"Start a private drill","The farmer opts into a fictional cyclone exercise in Gosaba. No weather warning is being issued.",[0,1,2]],
  [23,"Skip 48 hours","The exercise advances by two days. The farmer selects the affected plot for a practice report."],
  [26,"Keep practice separate","The farmer confirms some damage. Geniffy keeps the practice report separate from the working diary."],
  [30,"Correct the crop","The farmer edits the same plot, replacing rice with potato. The change needs confirmation."],
  [32,"Check the new source","After the correction, the same question retrieves the potato guidance from West Bengal IWD.",[0,5,8]],
  [35,"Erase the diary","After two confirmations, the test verifies that the regular plot, simulation data and local identity are gone."]
];
const turns = JSON.parse(readFileSync("eval_runs/rehearsal.json","utf8"));
const time = s => "0:0"+Math.floor(s/60)+":"+String(s%60).padStart(2,"0")+".00";
const events = [];
function wrap(text, limit) {
  return text.split("\n").map(line=>{
    const rows = [""];
    for (const word of line.split(" ")) {
      const candidate = (rows.at(-1)+" "+word).trim();
      if (candidate.length > limit) rows.push(word);
      else rows[rows.length-1] = candidate;
    }
    return rows.join("\n");
  }).join("\n");
}
scenes.forEach(([index,title,caption,lines],i)=>{
  const [action,reply] = turns[index];
  const excerpt = lines ? lines.map(n=>reply.split("\n")[n]).join("\n") : reply;
  function label(x,y,width,size,text,color="293719",font="Segoe UI",bold=0) {
    const style = "{\\an7\\pos("+x+","+y+")\\fn"+font+"\\fs"+size+"\\b"+bold+"\\1c&H"+color+"&\\fad(200,180)}";
    events.push("Dialogue: 0,"+time(i*9)+","+time(i*9+9)+",Default,,0,"+(1280-x-width)+",0,,"+style+text.replaceAll("\n","\\N"));
  }
  label(56,42,700,28,"Foshol Khata     /     West Bengal","293719","Segoe UI",1);
  label(938,46,320,22,"GENIFFY    +    TELEGRAM","506444","Segoe UI",1);
  label(56,152,484,21,"FIELD DIARY     /     "+String(i+1).padStart(2,"0")+" OF 20","506444","Segoe UI",1);
  label(53,202,502,57,title,"293719","Instrument Serif");
  label(56,290,450,30,wrap(caption,32));
  label(598,153,596,20,index===16?"SCHEDULED MESSAGE":"TEST INPUT","8DC4F7","Segoe UI",1);
  label(598,192,590,34,action,"EEFAFF","Nirmala UI");
  label(598,275,590,20,"BOT REPLY"+(lines?"    /    EXCERPT":""),"8DC4F7","Segoe UI",1);
  label(598,310,584,30,wrap(excerpt,44),"EEFAFF","Nirmala UI");
  label(56,553,1180,22,"Synthetic diary     /     Recorded text replay     /     Simulated clock and delivery     /     Live Geniffy during rehearsal","405536");
});
mkdirSync("output",{recursive:true});
writeFileSync("eval_runs/replay.ass",`[Script Info]
ScriptType: v4.00+
PlayResX: 1280
PlayResY: 720
WrapStyle: 0
[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Default,Segoe UI,28,&H00293719,&H000000FF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1
[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
`+events.join("\n"));
execFileSync(process.argv[2] || "ffmpeg",[
  "-loglevel","error","-y","-stream_loop","-1","-i","web/public/landing/mustard-breeze.mp4",
  "-vf","fps=12,crop=1280:126:0:196,pad=1280:720:0:594:color=0xfaf8ee,setsar=1,drawbox=x=552:y=118:w=673:h=410:color=0x214332:t=fill,ass=eval_runs/replay.ass:fontsdir=web/src/app/fonts",
  "-t","180","-an","-c:v","libx264","-preset","veryfast","-crf","23","-pix_fmt","yuv420p","-movflags","+faststart","output/diary-replay.mp4"
],{stdio:"inherit"});
