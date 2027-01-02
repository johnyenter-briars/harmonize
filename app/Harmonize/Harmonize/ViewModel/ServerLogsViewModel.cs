using System.Collections.ObjectModel;
using System.Windows.Input;
using Harmonize.Client;
using Harmonize.Service;
using Microsoft.Extensions.Logging;

namespace Harmonize.ViewModel;

public class ServerLogLine
{
    public string Text { get; set; } = string.Empty;
}

public class ServerLogsViewModel(
    MediaManager mediaManager,
    PreferenceManager preferenceManager,
    FailsafeService failsafeService,
    HarmonizeClient harmonizeClient,
    ILogger<ServerLogsViewModel> logger
) : BaseViewModel(mediaManager, preferenceManager, failsafeService)
{
    private string limitText = "100";
    public string LimitText
    {
        get => limitText;
        set => SetProperty(ref limitText, value);
    }

    private string errorMessage = string.Empty;
    public string ErrorMessage
    {
        get => errorMessage;
        set => SetProperty(ref errorMessage, value);
    }

    private ObservableCollection<ServerLogLine> lines = [];
    public ObservableCollection<ServerLogLine> Lines
    {
        get => lines;
        private set => SetProperty(ref lines, value);
    }

    public ICommand RefreshCommand => new Command(async () => await RefreshAsync());

    public async Task RefreshAsync()
    {
        if (!int.TryParse(LimitText, out var limit) || limit < 1 || limit > 1000)
        {
            ErrorMessage = "Enter a log count from 1 to 1000.";
            return;
        }

        if (FetchingData) return;
        FetchingData = true;
        ErrorMessage = string.Empty;
        try
        {
            var response = await harmonizeClient.GetServerLogs(limit);
            if (!response.Success || response.Value is null)
            {
                ErrorMessage = response.Message;
                return;
            }

            Lines = new ObservableCollection<ServerLogLine>(
                response.Value.Select(line => new ServerLogLine { Text = line })
            );
        }
        catch (Exception ex)
        {
            logger.LogError(ex, "Failed to load server logs");
            ErrorMessage = ex.Message;
        }
        finally
        {
            FetchingData = false;
        }
    }

    public override Task OnAppearingAsync() => RefreshAsync();
}
