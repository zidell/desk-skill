// Native Unicode launcher: does not depend on PowerShell script execution policy.
using System;
using System.IO;
using System.Text;
using System.Diagnostics;
using System.Collections.Generic;
using System.Web.Script.Serialization;
class DeskLauncher {
    static string Quote(string value){var s=new StringBuilder("\"");int slash=0;foreach(char c in value){if(c=='\\'){slash++;continue;}if(c=='"'){s.Append('\\',slash*2+1);s.Append(c);}else{s.Append('\\',slash);s.Append(c);}slash=0;}s.Append('\\',slash*2);s.Append('"');return s.ToString();}
    // Only enqueue on an already live bridge. Once published, never fall back
    // to spawning Python, even if the response is lost.
    static int? Relay(string[] args){
        if(String.IsNullOrEmpty(Environment.GetEnvironmentVariable("SSH_CONNECTION")) ||
           Environment.GetEnvironmentVariable("DESK_WINDOWS_INTERACTIVE")=="1" ||
           !String.IsNullOrEmpty(Environment.GetEnvironmentVariable("DESK_SSH_TIMEOUT")))return null;
        int i=args.Length>0 && args[0]=="-q"?1:0;
        if(i>=args.Length)return null;
        switch(args[i]){
            case "front":case "windows":case "see":case "look":case "shot":case "read":
            case "find":case "wait-for":case "say":case "wait":case "open":case "click-el":
            case "click-text":case "key":case "type":case "move":case "dclick":case "rclick":
            case "click":case "drag":case "scroll":case "sequence":break;
            default:return null;
        }
        string state=Environment.GetEnvironmentVariable("DESK_STATE");
        if(String.IsNullOrEmpty(state))state=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile),".cache","desk");
        string bridge=Path.Combine(state,"ssh-windows");
        if(!File.Exists(Path.Combine(state,"session.json")) ||
           (DateTime.UtcNow-File.GetLastWriteTimeUtc(Path.Combine(bridge,"worker-heartbeat"))).TotalSeconds>=3)return null;
        string id=Guid.NewGuid().ToString("N");
        string request=Path.Combine(bridge,"requests",id+".json");
        string reply=Path.Combine(bridge,"responses",id+".json");
        var json=new JavaScriptSerializer{MaxJsonLength=Int32.MaxValue};
        File.WriteAllText(request+".tmp",json.Serialize(new {args=args}),new UTF8Encoding(false));
        File.Move(request+".tmp",request);
        var clock=Stopwatch.StartNew();
        while(clock.Elapsed.TotalSeconds<600){
            if(File.Exists(reply)){
                string data=null;
                try{data=File.ReadAllText(reply,Encoding.UTF8);}
                catch(IOException){}catch(UnauthorizedAccessException){}
                if(data!=null){
                    try{File.Delete(reply);}catch(IOException){}catch(UnauthorizedAccessException){}
                    var result=json.Deserialize<Dictionary<string,object>>(data);
                    Console.Out.Write((string)result["stdout"]);
                    Console.Error.Write((string)result["stderr"]);
                    return (int)result["code"];
                }
            }
            System.Threading.Thread.Sleep(12);
        }
        Console.Error.WriteLine("desk: SSH 응답 시간 초과. 명령을 자동 재시도하지 않습니다.");
        return 2;
    }
    static int Main(string[] args){Console.OutputEncoding=new UTF8Encoding(false);try{int? code=Relay(args);if(code.HasValue)return code.Value;var cfg=new JavaScriptSerializer().Deserialize<Dictionary<string,string>>(File.ReadAllText(Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"desk-launch.json"),Encoding.UTF8));var argv=new List<string>{"-X","utf8",cfg["entry"]};argv.AddRange(args);var quoted=new List<string>();foreach(var a in argv)quoted.Add(Quote(a));var start=new ProcessStartInfo(cfg["python"],string.Join(" ",quoted)){UseShellExecute=false,CreateNoWindow=true,RedirectStandardOutput=true,RedirectStandardError=true,StandardOutputEncoding=Encoding.UTF8,StandardErrorEncoding=Encoding.UTF8};using(var p=new Process()){p.StartInfo=start;p.OutputDataReceived+=delegate(object s,DataReceivedEventArgs e){if(e.Data!=null)Console.Out.WriteLine(e.Data);};p.ErrorDataReceived+=delegate(object s,DataReceivedEventArgs e){if(e.Data!=null)Console.Error.WriteLine(e.Data);};p.Start();p.BeginOutputReadLine();p.BeginErrorReadLine();p.WaitForExit();return p.ExitCode;}}catch(Exception e){Console.Error.WriteLine("desk launcher: "+e.Message);return 2;}}
}
