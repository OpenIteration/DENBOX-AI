"""Makes a very small model of random numbers, laid out like a real one: python tinymodel.py FOLDER KIND (qwen3, qwen2 or llama) [seed]. It has a tokenizer with one token for each byte and a chat
template, is packed to 4 bits, and understands nothing. It shows that a program takes the right way, never that a model is good."""
import json, pathlib, sys
import mlx.core as mx, mlx.nn as nn
from mlx.utils import tree_flatten
TEMPLATE = ("{% for m in messages %}<|im_start|>{{ m.role }}\n{{ m.content }}<|im_end|>\n{% endfor %}{% if add_generation_prompt %}<|im_start|>assistant\n{% endif %}")


def make(folder, kind='qwen3', seed=11, width=128, layers=3):
    import importlib
    from tokenizers import Tokenizer, decoders, models, pre_tokenizers
    from transformers import PreTrainedTokenizerFast
    folder = pathlib.Path(folder); folder.mkdir(parents=True); marks = ['<|endoftext|>', '<|im_start|>', '<|im_end|>']
    t = Tokenizer(models.BPE(vocab={c: i for i, c in enumerate(sorted(pre_tokenizers.ByteLevel.alphabet()))}, merges=[])); t.pre_tokenizer = pre_tokenizers.ByteLevel(add_prefix_space=False); t.decoder = decoders.ByteLevel()
    f = PreTrainedTokenizerFast(tokenizer_object=t, eos_token='<|im_end|>', pad_token='<|endoftext|>', additional_special_tokens=marks, chat_template=TEMPLATE); f.save_pretrained(folder); size = len(f)
    cfg = dict(model_type=kind, hidden_size=width, num_hidden_layers=layers, intermediate_size=2 * width, num_attention_heads=4, num_key_value_heads=4, rms_norm_eps=1e-6, vocab_size=size, max_position_embeddings=4096, rope_theta=10000.0, tie_word_embeddings=True, eos_token_id=f.convert_tokens_to_ids('<|im_end|>'), **({'head_dim': width // 4} if kind != 'qwen2' else {}))
    lib = importlib.import_module('mlx_lm.models.' + kind); mx.random.seed(seed); model = lib.Model(lib.ModelArgs.from_dict(cfg)); nn.quantize(model, group_size=64, bits=4); mx.eval(model.parameters())
    mx.save_safetensors(str(folder / 'model.safetensors'), dict(tree_flatten(model.parameters())), metadata=dict(format='mlx')); pack = dict(group_size=64, bits=4)
    (folder / 'config.json').write_text(json.dumps(dict(cfg, quantization=pack, quantization_config=pack))); return folder


if __name__ == '__main__': mx.set_default_device(mx.cpu); make(sys.argv[1], sys.argv[2], int((sys.argv[3:] or ['11'])[0]))
