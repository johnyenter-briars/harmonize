using CommunityToolkit.Maui.Core;
using CommunityToolkit.Maui.Views;
using Harmonize.Client;

namespace Harmonize.Page.View;

public sealed class StreamTestPage : ContentPage
{
    private readonly HarmonizeClient client;
    private readonly MediaElement player;
    private readonly Label status;
    private readonly Label position;

    public StreamTestPage(HarmonizeClient client)
    {
        this.client = client;
        Title = "Stream Test";

        status = new Label { Text = "Tap Play to request a test stream from the configured server." };
        position = new Label { Text = "Position: 0:00" };
        player = new MediaElement
        {
            ShouldAutoPlay = true,
            ShouldShowPlaybackControls = true,
            HeightRequest = 90,
        };
        player.PositionChanged += OnPositionChanged;
        player.MediaOpened += (_, _) => status.Text = "Media opened. Play, pause, and seek should work now.";
        player.MediaFailed += (_, e) => status.Text = $"Playback failed: {e.ErrorMessage}";

        var play = new Button { Text = "Play test MP3" };
        play.Clicked += async (_, _) => await StartPlayback();

        var pause = new Button { Text = "Pause" };
        pause.Clicked += (_, _) => player.Pause();

        var seek = new Button { Text = "Seek to middle" };
        seek.Clicked += async (_, _) =>
        {
            if (player.Duration > TimeSpan.Zero)
            {
                try
                {
                    await player.SeekTo(TimeSpan.FromTicks(player.Duration.Ticks / 2), CancellationToken.None);
                    status.Text = "Seek requested. Check the server log for a new byte range.";
                }
                catch (Exception ex)
                {
                    status.Text = $"Seek failed: {ex.Message}";
                }
            }
        };

        Content = new VerticalStackLayout
        {
            Padding = 20,
            Spacing = 14,
            Children =
            {
                new Label { Text = "Streams the server's test MP3 over HTTP. Configure the server address and credentials in Settings first." },
                status,
                player,
                position,
                play,
                pause,
                seek,
            },
        };
    }

    private async Task StartPlayback()
    {
        status.Text = "Requesting playback session...";
        try
        {
            var session = await client.CreateStreamTestSession();
            player.Source = MediaSource.FromUri(client.GetStreamTestAudioUrl(session.Token));
            status.Text = "Opening stream from Harmonize...";
        }
        catch (Exception ex)
        {
            status.Text = $"Could not start stream: {ex.Message}";
        }
    }

    private void OnPositionChanged(object? sender, MediaPositionChangedEventArgs e)
    {
        position.Text = $"Position: {e.Position:mm\\:ss} / {player.Duration:mm\\:ss}";
    }

    protected override void OnDisappearing()
    {
        player.Stop();
        base.OnDisappearing();
    }
}
