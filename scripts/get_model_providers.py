from litellm import get_valid_models

if __name__ == "__main__":
    valid_models = get_valid_models(check_provider_endpoint=True)
    print(valid_models)
