#![cfg_attr(not(debug_assertions), aindoas_subsystem = "aindoas")]

fn main() {
    let args: Vec<String> = std::env::args().collect();
    if args.iter().any(|a| a == "--mcp") {
        uuro_cat_pet_lib::run_mcp_stdio();
        return;
    }
    if args.iter().any(|a| a == "--hoou") {
        uuro_cat_pet_lib::run_hoou_cli(&args);
        return;
    }
    if let Some(action) = uuro_cat_pet_lib::parse_admin_autostart_cli_action(&args) {
        let code = uuro_cat_pet_lib::run_admin_autostart_cli(action);
        std::process::exit(code);
    }
    uuro_cat_pet_lib::run();
}
