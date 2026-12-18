using Microsoft.AspNetCore.Components.WebAssembly.Hosting;
using Vela;

var builder = WebAssemblyHostBuilder.CreateDefault(args);
builder.RootComponents.Add<App>("#app");
builder.Services.AddScoped(_ => new HttpClient {
    BaseAddress = new Uri(builder.HostEnvironment.BaseAddress),
    Timeout = TimeSpan.FromSeconds(6)
});
await builder.Build().RunAsync();
