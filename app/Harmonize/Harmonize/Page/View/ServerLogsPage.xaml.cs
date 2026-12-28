using Harmonize.ViewModel;

namespace Harmonize.Page.View;

public partial class ServerLogsPage : BasePage<ServerLogsViewModel>
{
    public ServerLogsPage(ServerLogsViewModel viewModel) : base(viewModel)
    {
        InitializeComponent();
    }

    protected override async void OnAppearing()
    {
        base.OnAppearing();
        await BindingContext.OnAppearingAsync();
    }
}
